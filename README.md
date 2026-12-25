# AI Smart Travel Planner: Destination Research Agent (Person 1)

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
- لو API وقع أو المدينة مش موجودة → بيرجع من `data/cache` أو `data/mock_destinations.json` (باريس، إسطنبول، دبي، القاهرة).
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
Destination Agent -> Budget Agent -> Hotel & Transport Agent.
Each step depends on the previous one: the budget uses the attraction costs,
and the hotel agent uses the budget limits.

## RAG
We search our own documents (data/docs) using TF-IDF and add the
matching passages, with their source, to the trip insights.

## Guardrails
1. Input validation for city, budget and days (gui/helpers.py).
2. Schema validation with Pydantic (schemas/).
3. Weather and currency come from APIs, never from the LLM (agents/destination_agent.py).
4. Over-budget results need the user's approval (agents/hotel_transport_agent.py).

## Test Results
59 tests passed (49 in tests/, 10 in budget_agent_task2/).
