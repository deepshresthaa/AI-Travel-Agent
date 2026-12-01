import os
from dotenv import load_dotenv
from groq import Groq
load_dotenv()

m=Groq(api_key=os.getenv("GROQ_API_KEY"))
model="openai/gpt-oss-120b"

def iata_finder(location):
    system_prompt={
        "role":"system",
        "content":"You are an expert 3 letter iata finder. Your job is to just return those three letter, and nothing else."
    }
    user_prompt={
        "role":"user",
        "content":f"what is the 3 letter iata  for airport near {location}."
    }
    messages=[
    system_prompt,user_prompt
    ]
    a=m.chat.completions.create(
        messages=messages,
        model=model
    )
    result=a.choices[0].message.content
    return result

# def tavily_search(query):
#     response=client.search(
#         query=query,
#         max_results=5
#     )

#     results=[]

#     for i,r in enumerate(response["results"],1):
#         title=r.get("title","Unknown")
#         url=r.get("url","")
#         snippet=r.get("content","").strip()

#         if len(snippet) > 300:
#             snippet =snippet[:300].rsplit(" ",1)[0] + "..."
#         results.append(f"{i}. **{title}**\n {url}\n {snippet}")
#     return "\n\n".join(results)

# ans=tavily_search('what is the iata for london, uk based airports just return the 3 letters iata')
# print(ans)
