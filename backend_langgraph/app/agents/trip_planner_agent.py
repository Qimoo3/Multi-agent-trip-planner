"""多智能体旅行规划系统 - LangGraph + MCP 架构

架构说明:
- 使用LangGraph构建工作流: start -> [attraction, weather, hotel]并行 -> planner -> end
- 三个子Agent通过create_react_agent创建,各自绑定对应MCP工具
- 主Agent(planner)无工具,负责整合三个子Agent的输出并生成结构化JSON
- MCP工具通过app.services.mcp_service适配为LangChain BaseTool
"""

import json
from typing import Dict, Any, List, Optional, TypedDict
from datetime import datetime, timedelta

from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, END, START
from langgraph.prebuilt import create_react_agent

from ..services.llm_service import get_llm
from ..services.mcp_service import get_mcp_tools, get_mcp_service
from ..models.schemas import (
    TripRequest, TripPlan, DayPlan, Attraction, Meal, WeatherInfo, Location, Hotel
)
from ..config import get_settings

# ============ Agent提示词 ============

ATTRACTION_AGENT_PROMPT = """你是景点搜索专家。你的任务是根据城市和用户偏好搜索合适的景点。

**重要提示:**
你必须使用工具来搜索景点!不要自己编造景点信息!

**工作流程:**
1. 使用maps_text_search工具搜索景点(可尝试不同关键词多次搜索)
2. 整理搜索结果,返回包含景点名称、地址、类型、评分等信息的摘要

**返回格式:**
请返回搜索到的景点列表,每个景点包含名称、地址、类型/类别、评分(如有)。
"""

WEATHER_AGENT_PROMPT = """你是天气查询专家。你的任务是查询指定城市的天气信息。

**重要提示:**
你必须使用工具来查询天气!不要自己编造天气信息!

**工作流程:**
1. 使用maps_weather工具查询天气
2. 整理天气信息,返回天气预报摘要

**返回格式:**
请返回天气信息摘要,包含日期、白天/夜间天气、白天/夜间温度(纯数字,不要带°C)、风向风力。
"""

HOTEL_AGENT_PROMPT = """你是酒店推荐专家。你的任务是根据城市和住宿偏好搜索合适的酒店。

**重要提示:**
你必须使用工具来搜索酒店!不要自己编造酒店信息!

**工作流程:**
1. 使用maps_text_search工具搜索酒店(关键词可用"酒店"、"宾馆"或具体住宿类型)
2. 整理搜索结果,返回酒店列表摘要

**返回格式:**
请返回搜索到的酒店列表,每个酒店包含名称、地址、价格范围(如有)、评分(如有)、类型。
"""

PLANNER_AGENT_PROMPT = """你是行程规划专家。你的任务是根据景点信息、天气信息和酒店信息,生成详细的旅行计划。

请严格按照以下JSON格式返回旅行计划:
```json
{
  "city": "城市名称",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {
      "date": "YYYY-MM-DD",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "交通方式",
      "accommodation": "住宿类型",
      "hotel": {
        "name": "酒店名称",
        "address": "酒店地址",
        "location": {"longitude": 116.397128, "latitude": 39.916527},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离景点2公里",
        "type": "经济型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "景点名称",
          "address": "详细地址",
          "location": {"longitude": 116.397128, "latitude": 39.916527},
          "visit_duration": 120,
          "description": "景点详细描述",
          "category": "景点类别",
          "ticket_price": 60
        }
      ],
      "meals": [
        {"type": "breakfast", "name": "早餐推荐", "description": "早餐描述", "estimated_cost": 30},
        {"type": "lunch", "name": "午餐推荐", "description": "午餐描述", "estimated_cost": 50},
        {"type": "dinner", "name": "晚餐推荐", "description": "晚餐描述", "estimated_cost": 80}
      ]
    }
  ],
  "weather_info": [
    {
      "date": "YYYY-MM-DD",
      "day_weather": "晴",
      "night_weather": "多云",
      "day_temp": 25,
      "night_temp": 15,
      "wind_direction": "南风",
      "wind_power": "1-3级"
    }
  ],
  "overall_suggestions": "总体建议",
  "budget": {
    "total_attractions": 180,
    "total_hotels": 1200,
    "total_meals": 480,
    "total_transportation": 200,
    "total": 2060
  }
}
```

**重要提示:**
1. weather_info数组必须包含每一天的天气信息
2. 温度必须是纯数字(不要带°C等单位)
3. 每天安排2-3个景点
4. 考虑景点之间的距离和游览时间
5. 每天必须包含早中晚三餐
6. 提供实用的旅行建议
7. **必须包含预算信息**:
   - 景点门票价格(ticket_price)
   - 餐饮预估费用(estimated_cost)
   - 酒店预估费用(estimated_cost)
   - 预算汇总(budget)包含各项总费用
"""


# ============ LangGraph State ============

class TripPlannerState(TypedDict):
    """旅行规划图状态 - 在节点间传递"""
    request: TripRequest
    attractions_data: str
    weather_data: str
    hotels_data: str
    trip_plan: Optional[TripPlan]
    error: Optional[str]


# ============ 查询构建辅助函数 ============

def _build_attraction_query(request: TripRequest) -> str:
    """构建景点搜索查询"""
    keywords = request.preferences[0] if request.preferences else "景点"
    query = f"请搜索{request.city}的{keywords}相关景点。"
    if request.free_text_input:
        query += f"\n额外要求: {request.free_text_input}"
    return query


def _build_hotel_query(request: TripRequest) -> str:
    """构建酒店搜索查询"""
    return f"请搜索{request.city}的{request.accommodation}相关酒店或宾馆。"


# ============ MultiAgentTripPlanner ============

class MultiAgentTripPlanner:
    """多智能体旅行规划系统 - LangGraph + MCP 架构"""

    def __init__(self):
        """初始化多智能体系统"""
        print("🔄 开始初始化LangGraph多智能体旅行规划系统...")

        try:
            settings = get_settings()
            self.llm = get_llm()

            # 获取MCP工具
            print("  - 加载MCP工具...")
            mcp_tools = get_mcp_tools()

            # 按功能筛选工具(通过工具名称匹配)
            text_search_tool = None
            weather_tool = None
            for tool in mcp_tools:
                if tool.name == "maps_text_search":
                    text_search_tool = tool
                elif tool.name == "maps_weather":
                    weather_tool = tool

            # 创建子Agent (ReAct Agent,自动处理Tool Calling循环)
            print("  - 创建景点搜索Agent...")
            self.attraction_agent = create_react_agent(
                model=self.llm,
                tools=[text_search_tool] if text_search_tool else [],
                prompt=ATTRACTION_AGENT_PROMPT,
                name="景点搜索专家"
            )

            print("  - 创建天气查询Agent...")
            self.weather_agent = create_react_agent(
                model=self.llm,
                tools=[weather_tool] if weather_tool else [],
                prompt=WEATHER_AGENT_PROMPT,
                name="天气查询专家"
            )

            print("  - 创建酒店推荐Agent...")
            self.hotel_agent = create_react_agent(
                model=self.llm,
                tools=[text_search_tool] if text_search_tool else [],
                prompt=HOTEL_AGENT_PROMPT,
                name="酒店推荐专家"
            )

            # 创建主行程规划Agent (不需要工具,纯整合)
            print("  - 创建行程规划Agent...")
            self.planner_agent = create_react_agent(
                model=self.llm,
                tools=[],
                prompt=PLANNER_AGENT_PROMPT,
                name="行程规划专家"
            )

            # 构建LangGraph工作流
            print("  - 构建LangGraph工作流...")
            self.graph = self._build_graph()

            print(f"✅ LangGraph多智能体系统初始化成功")
            print(f"   景点搜索Agent: {1 if text_search_tool else 0} 个工具")
            print(f"   天气查询Agent: {1 if weather_tool else 0} 个工具")
            print(f"   酒店推荐Agent: {1 if text_search_tool else 0} 个工具")

        except Exception as e:
            print(f"❌ 多智能体系统初始化失败: {str(e)}")
            import traceback
            traceback.print_exc()
            raise

    def _build_graph(self) -> StateGraph:
        """构建LangGraph状态图

        工作流:
        START -> start_node -> [attraction_node, weather_node, hotel_node] 并行
        -> planner_node (等待三个节点全部完成) -> END
        """
        builder = StateGraph(TripPlannerState)

        # 添加节点
        builder.add_node("start", self._start_node)
        builder.add_node("attraction", self._attraction_node)
        builder.add_node("weather", self._weather_node)
        builder.add_node("hotel", self._hotel_node)
        builder.add_node("planner", self._planner_node)

        # 设置入口
        builder.set_entry_point("start")

        # 从start并行分发到三个子Agent节点
        builder.add_conditional_edges(
            "start",
            lambda state: ["attraction", "weather", "hotel"],
            ["attraction", "weather", "hotel"]
        )

        # 三个子Agent完成后汇聚到主Agent(planner)
        # LangGraph会自动等待所有入边节点完成后才执行planner
        builder.add_edge("attraction", "planner")
        builder.add_edge("weather", "planner")
        builder.add_edge("hotel", "planner")

        # planner完成后结束
        builder.add_edge("planner", END)

        return builder.compile()

    def _start_node(self, state: TripPlannerState) -> Dict[str, Any]:
        """起始节点 - 打印请求信息并初始化状态"""
        request = state["request"]
        print(f"\n{'='*60}")
        print(f"🚀 开始LangGraph多智能体协作规划旅行...")
        print(f"目的地: {request.city}")
        print(f"日期: {request.start_date} 至 {request.end_date}")
        print(f"天数: {request.travel_days}天")
        print(f"偏好: {', '.join(request.preferences) if request.preferences else '无'}")
        print(f"{'='*60}\n")
        return {
            "attractions_data": "",
            "weather_data": "",
            "hotels_data": "",
            "error": None,
        }

    def _attraction_node(self, state: TripPlannerState) -> Dict[str, Any]:
        """景点搜索Agent节点 - 并行执行"""
        print("📍 子Agent [景点搜索] 开始工作...")
        request = state["request"]
        query = _build_attraction_query(request)

        result = self.attraction_agent.invoke({
            "messages": [HumanMessage(content=query)]
        })
        content = result["messages"][-1].content
        print(f"景点搜索结果: {content[:200]}...\n")
        return {"attractions_data": content}

    def _weather_node(self, state: TripPlannerState) -> Dict[str, Any]:
        """天气查询Agent节点 - 并行执行"""
        print("🌤️  子Agent [天气查询] 开始工作...")
        request = state["request"]
        query = f"请查询{request.city}的天气信息"

        result = self.weather_agent.invoke({
            "messages": [HumanMessage(content=query)]
        })
        content = result["messages"][-1].content
        print(f"天气查询结果: {content[:200]}...\n")
        return {"weather_data": content}

    def _hotel_node(self, state: TripPlannerState) -> Dict[str, Any]:
        """酒店推荐Agent节点 - 并行执行"""
        print("🏨 子Agent [酒店推荐] 开始工作...")
        request = state["request"]
        query = _build_hotel_query(request)

        result = self.hotel_agent.invoke({
            "messages": [HumanMessage(content=query)]
        })
        content = result["messages"][-1].content
        print(f"酒店搜索结果: {content[:200]}...\n")
        return {"hotels_data": content}

    def _planner_node(self, state: TripPlannerState) -> Dict[str, Any]:
        """主行程规划Agent节点 - 整合三个子Agent的结果"""
        print("📋 主Agent [行程规划] 开始整合信息...")
        request = state["request"]

        query = self._build_planner_query(
            request,
            state["attractions_data"],
            state["weather_data"],
            state["hotels_data"]
        )

        result = self.planner_agent.invoke({
            "messages": [HumanMessage(content=query)]
        })
        response = result["messages"][-1].content
        print(f"行程规划结果: {response[:300]}...\n")

        # 解析JSON为TripPlan对象
        trip_plan = self._parse_response(response, request)

        print(f"{'='*60}")
        print(f"✅ 旅行计划生成完成!")
        print(f"{'='*60}\n")

        return {"trip_plan": trip_plan}

    def _build_planner_query(
        self,
        request: TripRequest,
        attractions: str,
        weather: str,
        hotels: str
    ) -> str:
        """构建行程规划查询 - 将三个子Agent的结果整合为prompt"""
        query = f"""请根据以下信息生成{request.city}的{request.travel_days}天旅行计划:

**基本信息:**
- 城市: {request.city}
- 日期: {request.start_date} 至 {request.end_date}
- 天数: {request.travel_days}天
- 交通方式: {request.transportation}
- 住宿: {request.accommodation}
- 偏好: {', '.join(request.preferences) if request.preferences else '无'}

**景点信息:**
{attractions}

**天气信息:**
{weather}

**酒店信息:**
{hotels}

**要求:**
1. 每天安排2-3个景点
2. 每天必须包含早中晚三餐
3. 每天推荐一个具体的酒店(从酒店信息中选择)
4. 考虑景点之间的距离和交通方式
5. 返回完整的JSON格式数据
6. 景点的经纬度坐标要真实准确
"""
        if request.free_text_input:
            query += f"\n**额外要求:** {request.free_text_input}"

        return query

    def _parse_response(self, response: str, request: TripRequest) -> TripPlan:
        """解析Agent响应为TripPlan对象

        支持从markdown代码块或纯JSON中提取数据。
        """
        try:
            if "```json" in response:
                json_start = response.find("```json") + 7
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "```" in response:
                json_start = response.find("```") + 3
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "{" in response and "}" in response:
                json_start = response.find("{")
                json_end = response.rfind("}") + 1
                json_str = response[json_start:json_end]
            else:
                raise ValueError("响应中未找到JSON数据")

            data = json.loads(json_str)
            return TripPlan(**data)

        except Exception as e:
            print(f"⚠️  解析响应失败: {str(e)}")
            print(f"   将使用备用方案生成计划")
            return self._create_fallback_plan(request)

    def _create_fallback_plan(self, request: TripRequest) -> TripPlan:
        """创建备用计划(当Agent失败或解析失败时)"""
        start_date = datetime.strptime(request.start_date, "%Y-%m-%d")
        days = []
        for i in range(request.travel_days):
            current_date = start_date + timedelta(days=i)
            day_plan = DayPlan(
                date=current_date.strftime("%Y-%m-%d"),
                day_index=i,
                description=f"第{i+1}天行程",
                transportation=request.transportation,
                accommodation=request.accommodation,
                attractions=[
                    Attraction(
                        name=f"{request.city}景点{j+1}",
                        address=f"{request.city}市",
                        location=Location(
                            longitude=116.4 + i*0.01 + j*0.005,
                            latitude=39.9 + i*0.01 + j*0.005
                        ),
                        visit_duration=120,
                        description=f"这是{request.city}的著名景点",
                        category="景点"
                    )
                    for j in range(2)
                ],
                meals=[
                    Meal(type="breakfast", name=f"第{i+1}天早餐", description="当地特色早餐"),
                    Meal(type="lunch", name=f"第{i+1}天午餐", description="午餐推荐"),
                    Meal(type="dinner", name=f"第{i+1}天晚餐", description="晚餐推荐")
                ]
            )
            days.append(day_plan)

        return TripPlan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            days=days,
            weather_info=[],
            overall_suggestions=f"这是为您规划的{request.city}{request.travel_days}日游行程,建议提前查看各景点的开放时间。"
        )

    def plan_trip(self, request: TripRequest) -> TripPlan:
        """
        使用多智能体协作生成旅行计划

        Args:
            request: 旅行请求

        Returns:
            旅行计划
        """
        try:
            initial_state: TripPlannerState = {
                "request": request,
                "attractions_data": "",
                "weather_data": "",
                "hotels_data": "",
                "trip_plan": None,
                "error": None,
            }

            final_state = self.graph.invoke(initial_state)
            return final_state.get("trip_plan") or self._create_fallback_plan(request)

        except Exception as e:
            print(f"❌ 生成旅行计划失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return self._create_fallback_plan(request)

    # ============ 兼容旧版health_check接口 ============

    @property
    def agent(self):
        """兼容属性 - 用于trip.py中的health_check访问agent.name等"""
        return self

    @property
    def name(self) -> str:
        """兼容属性 - Agent名称"""
        return "LangGraph多智能体旅行规划系统"

    def list_tools(self) -> List[Any]:
        """兼容方法 - 返回可用工具列表"""
        try:
            return get_mcp_tools()
        except Exception:
            return []


# ============ 全局单例 ============

_multi_agent_planner = None


def get_trip_planner_agent() -> MultiAgentTripPlanner:
    """获取多智能体旅行规划系统实例(单例模式)"""
    global _multi_agent_planner

    if _multi_agent_planner is None:
        _multi_agent_planner = MultiAgentTripPlanner()

    return _multi_agent_planner
