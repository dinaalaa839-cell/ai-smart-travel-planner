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
