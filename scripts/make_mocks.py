"""بيولّد data/mock_destinations.json (بيانات ديمو جاهزة لباقي الفريق)."""
import json
from pathlib import Path

A = lambda n, c, d, cost, h, loc: dict(name=n, category=c, description=d, estimated_cost_usd=cost, duration_hours=h, location=loc)

M = {
 "paris": dict(city="Paris", country="France", currency="EUR",
   attractions=[A("Eiffel Tower","landmark","Iconic iron tower with city views.",30,2,"7th arr."),
                A("Louvre Museum","museum","World's largest art museum, home of the Mona Lisa.",22,4,"1st arr."),
                A("Notre-Dame Cathedral","religious","Gothic cathedral on Île de la Cité.",0,1.5,"Île de la Cité"),
                A("Montmartre & Sacré-Cœur","landmark","Hilltop artists' quarter with great views.",0,3,"18th arr."),
                A("Seine River Cruise","nature","Scenic boat tour past major monuments.",18,1,"Seine")],
   activities=["Café hopping","Seine cruise","Macaron tasting","Shopping on Champs-Élysées","Evening walk at Trocadéro"],
   weather=dict(avg_temp_c=12.0,condition="Partly cloudy",best_clothes="Warm jacket and layers"),
   key_insights=["Buy museum tickets online to skip lines.","Metro is the cheapest way around.","Many museums close on Mondays or Tuesdays."]),
 "istanbul": dict(city="Istanbul", country="Türkiye", currency="TRY",
   attractions=[A("Hagia Sophia","religious","Historic Byzantine monument turned mosque.",0,1.5,"Sultanahmet"),
                A("Topkapı Palace","museum","Ottoman sultans' palace and museum.",20,3,"Sultanahmet"),
                A("Grand Bazaar","shopping","One of the world's oldest covered markets.",0,2.5,"Fatih"),
                A("Bosphorus Cruise","nature","Boat ride between Europe and Asia.",15,2,"Bosphorus"),
                A("Galata Tower","landmark","Medieval tower with panoramic views.",18,1,"Galata")],
   activities=["Turkish breakfast","Hammam experience","Ferry to Kadıköy","Street food tour","Tea at Çamlıca hill"],
   weather=dict(avg_temp_c=15.0,condition="Partly cloudy",best_clothes="Light jacket and comfortable clothes"),
   key_insights=["Get an Istanbulkart for transport.","Dress modestly when visiting mosques.","Bargain politely in bazaars."]),
 "dubai": dict(city="Dubai", country="United Arab Emirates", currency="AED",
   attractions=[A("Burj Khalifa","landmark","Tallest building in the world.",45,2,"Downtown"),
                A("Dubai Mall & Fountain","shopping","Huge mall with free fountain show.",0,3,"Downtown"),
                A("Desert Safari","nature","Dune bashing, camel ride and dinner.",60,6,"Desert"),
                A("Dubai Creek & Al Fahidi","landmark","Old Dubai, abra rides and souks.",2,2.5,"Bur Dubai"),
                A("Jumeirah Beach","nature","Public beach facing Burj Al Arab.",0,2,"Jumeirah")],
   activities=["Gold & spice souk","Abra ride","Marina walk","Brunch","Sunset desert dinner"],
   weather=dict(avg_temp_c=27.0,condition="Clear sky",best_clothes="Light breathable clothes, sunscreen and sunglasses"),
   key_insights=["Summer is extremely hot, prefer Nov-Mar.","Metro is clean and cheap.","Book Burj Khalifa at sunset in advance."]),
 "cairo": dict(city="Cairo", country="Egypt", currency="EGP",
   attractions=[A("Pyramids of Giza","landmark","The last surviving wonder of the ancient world.",15,3,"Giza"),
                A("Egyptian Museum","museum","Vast collection of pharaonic antiquities.",12,3,"Tahrir"),
                A("Khan el-Khalili","shopping","Historic bazaar in Islamic Cairo.",0,2.5,"Islamic Cairo"),
                A("Citadel of Saladin","landmark","Medieval fortress with the Muhammad Ali Mosque.",8,2,"Citadel"),
                A("Nile Felucca Ride","nature","Sailboat ride on the Nile.",6,1,"Nile")],
   activities=["Koshary tasting","Nile dinner cruise","Coffee in El Fishawy","Sound & light show","Day trip to Saqqara"],
   weather=dict(avg_temp_c=22.0,condition="Clear sky",best_clothes="Light jacket and comfortable clothes"),
   key_insights=["Visit the Pyramids early morning.","Use Uber/Careem for easy pricing.","Carry small cash for tips."]),
}
out = Path(__file__).resolve().parent.parent / "data" / "mock_destinations.json"
out.write_text(json.dumps(M, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", out)
