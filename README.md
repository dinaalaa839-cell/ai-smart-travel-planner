# AI Smart Travel Planner

A multi-agent system: the user enters a destination, budget, days and preferences, and the system plans the trip.

| Agent | Owner | Role |
|---|---|---|
| Destination Research Agent | Person 1 | Weather, attractions, currency and key insights for the city |
| Budget Agent | Person 2 | Splits the budget (hotel, food, transport, attractions) and sets caps |
| Hotel & Transport Agent | Person 3 | Hotels and transport options that fit the caps |
| Orchestrator + Streamlit GUI | Person 4 | Connects the agents (`integration/orchestrator.py`) and shows the result (`app.py`) |

Run everything: `pip install -r requirements.txt` then `python -m streamlit run app.py`.
Run the tests: `python -m pytest` (main suite) and `cd budget_agent_task2 && python -m pytest` (Budget Agent).

---

## Destination Research Agent (Person 1)

## التشغيل
```bash
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # حط ANTHROPIC_API_KEY (اختياري)
python -m agents.destination_agent Paris --prefs "museums, food"
python -m pytest
```

## الاستخدام من باقي الفريق
```python
from agents.destination_agent import research_destination
data = research_destination("Paris", preferences="museums")   # -> DestinationData
```
- **المدخلات:** اسم المدينة + تفضيلات (اختياري)
- **المخرجات:** `DestinationData` (انظر `schemas/destination.py`)
- كل التكاليف `estimated_cost_usd` للفرد بالدولار.
- لو API وقع أو المدينة مش موجودة → بيرجع من `data/cache` أو `data/mock_destinations.json` (9 مدن: باريس، إسطنبول، دبي، القاهرة، روما، طوكيو، لندن، برشلونة، نيويورك).
- من غير `ANTHROPIC_API_KEY` الـ Agent بيشتغل بنسخة rule-based.

## LangGraph
`tools/langchain_tools.py` فيه `ALL_TOOLS`، و`research_destination` تصلح تكون node مباشرة.

---

## Hotel & Transport Agent (Person 3)

### التشغيل
```bash
python -m agents.hotel_transport_agent Paris --nights 4 --budget 800
python -m pytest
```

### الاستخدام من باقي الفريق
```python
from agents.hotel_transport_agent import find_stay_and_transport

stay = find_stay_and_transport(
    "Paris",            # نفس المدينة اللي اتبعتت للـ Destination Agent
    nights=4,
    budget_usd=800,     # من الـ Budget Agent (اختياري)
    destination=destination_data,  # DestinationData من Person 1 (اختياري)
)                       # -> HotelTransportData
```

- **المدخلات:** المدينة، عدد الليالي، الميزانية الكلية للفرد (اختياري)، و`DestinationData` (اختياري).
- **المخرجات:** `HotelTransportData` (انظر `schemas/hotel_transport.py`): فنادق، وسايل انتقال، إجمالي الفندق، إجمالي الانتقال، الإجمالي الكلي، وهل داخل الميزانية.
- كل التكاليف `USD` للفرد، زي باقي الـ Agents.
- المدن اللي ليها بيانات منسقة: باريس، إسطنبول، دبي، القاهرة (`data/mock_hotels.json` و `data/mock_transport.json`). أي مدينة تانية بترجع تقدير تقريبي.
- **الأسعار ما بتتكتبش بواسطة الـ LLM أبدًا**؛ بتيجي من البيانات أو من التقدير، عشان ما يخترعش أرقام.

### LangGraph
`get_hotels_and_transport` موجودة في `tools/langchain_tools.py` ضمن `ALL_TOOLS`،
و`find_stay_and_transport` تصلح تكون node مباشرة بعد الـ Budget Agent.

### تشغيل كامل ببيانات اللي قبلك
```bash
python demo_person3.py                 # باريس، ميزانية 1800، 5 أيام
python demo_person3.py Istanbul 1200 4 # مدينة وميزانية وأيام تانية
```
`demo_person3.py` بينادي Destination Agent (Person 1) وياخد `DestinationData`،
وبيقرا الـ handoff بتاع Budget Agent (Person 2) من `data/person3_handoff_example.json`،
وبعدين بينادي `find_stay_and_transport` ويطبع النتيجة بشكل مقروء.


---

## GUI (Person 4) - Streamlit app

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
python -m streamlit run app.py
```
`app.py` talks to the backend **only** through `integration.orchestrator.plan_trip()`.
Helper modules live in `gui/` (styles, pure helpers, map geocoding, PDF report).
Tests: `python -m pytest tests/test_gui_helpers.py tests/test_gui_app.py`


## Pattern: Sequential Pipeline
Destination Agent -> Budget Agent -> Hotel & Transport Agent, run in order by `integration/orchestrator.py`
(plain Python; each agent runs through an adapter in `integration/`).

**Why this pattern fits the task:** every step needs the output of the previous one.
- The Budget Agent needs the attraction costs (`estimated_cost_usd`) from the Destination Agent.
- The Hotel & Transport Agent needs the caps (`max_hotel_budget_total`, ...) from the Budget Agent.

Running them in parallel would not work, because the later agents would not have their inputs yet.
Each agent has one clear job and a Pydantic schema as the contract between them.

## Tools
- Destination Agent: Open-Meteo (weather + geocoding), Wikipedia / OpenTripMap (attractions), REST Countries (currency).
- Hotel & Transport Agent: hotel and transport lookup tools (`tools/hotels.py`, `tools/transport.py`).
- All tools are also wrapped as LangChain tools in `tools/langchain_tools.py`.

## RAG
We search our own documents (`data/docs/<city>.md`, one file per city for all 9 curated cities) using TF-IDF
and add the best matching passages, with their source, to the trip insights.
The user's preferences (food, museums, history, ...) are the search query.

## Guardrails
1. Input validation for city, budget and days (`gui/helpers.py`): empty or too long names, unsupported characters, budget <= 0, days outside 1-30.
2. Schema validation with Pydantic (`schemas/`, `budget_agent_task2/schemas.py`); the Budget Agent rejects unknown fields and negative values.
3. Weather and currency come from APIs, never from the LLM (`agents/destination_agent.py`); hotel and transport prices are never written by the LLM.
4. Over-budget results are flagged (`within_budget = False`); the agent returns the cheapest option and proposes a reallocation for the user to decide (`agents/hotel_transport_agent.py`).
5. Fallbacks: if an API fails, the Destination Agent uses curated data, and map points farther than 60 km from the city are rejected (`gui/geo.py`).

## Test Results
61 tests passed in `tests/` (`python -m pytest`) and 10 passed in `budget_agent_task2/`, 71 in total.
Full output: `docs/test_results.txt`.
