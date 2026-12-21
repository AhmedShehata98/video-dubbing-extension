from os import getenv

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# from langchain_google_genai import ChatGoogleGenerativeAI

# main.py loads .env only after importing the routers, so load it here too.
load_dotenv()

llm = ChatOpenAI(
    use_responses_api=False,
    model=getenv("MODEL_ID"),
    api_key=getenv("OPENAI_API_KEY"),
    base_url=getenv("BASE_URL"),
    reasoning_effort="medium",
)
# llm = ChatGoogleGenerativeAI(model=getenv("GEMINI_MODEL", "gemini-3.8-flash"))
