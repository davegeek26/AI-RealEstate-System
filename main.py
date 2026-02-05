from fastapi import FastAPI #importing the class
from fastapi.middleware.cors import CORSMiddleware
import os
from pydantic import BaseModel
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
import openai
from langchain.tools import tool 
from langchain.agents import create_agent
from dotenv import load_dotenv
load_dotenv()
CHROMA_PATH = "chroma"
openai.api_key = os.environ['OPENAI_API_KEY']
embedding_function = OpenAIEmbeddings(api_key=openai.api_key)
db = Chroma(
    persist_directory=CHROMA_PATH,
    embedding_function=embedding_function
)
model = ChatOpenAI()

@tool(response_format="content")
def retrieve_context(queryText: str, min_score: float = 0.5):
    """Retrieve relevant context from the vector database given a query text"""
    results = db.similarity_search_with_relevance_scores(queryText, k=10)
    filtered_chunks = [doc.page_content for doc, score in results if score >= min_score]
    if not filtered_chunks:
        return "No relevant context found."
    context_text = "\n\n---\n\n".join(filtered_chunks)
    return context_text

tools = [retrieve_context]

prompt = """You are an AI assistant helping users find information from their own data.
       You have acess to the retrieve_context tool that will provide relevant information from the user's question
       Use the tool to help answer the user's question.
       If the tool does not provide relevant information, DO NOT GIVE A RESPONSE WHATSOVER.
       DO NOT HALLUCINATE ANSWERS."""
agent = create_agent(model=model, tools=tools, system_prompt=prompt)

app = FastAPI() # app is an instance of FastAPI
class QueryRequest(BaseModel): # expects a json body with key called text from the frontend
    Querytext: str
origins = [
    "http://localhost:3000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/send-text") 
async def recieve_text(request: QueryRequest):
    queryText = request.Querytext
    if queryText:
        result = agent.invoke({"messages": [{"role": "user", "content": queryText}]})
        final_answer = result["messages"][-1].content
    return {"AIresponse": final_answer}