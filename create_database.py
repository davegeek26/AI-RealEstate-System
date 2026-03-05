from langchain_community.document_loaders.directory import DirectoryLoader
from langchain_community.document_loaders.unstructured import UnstructuredFileLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document 
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma
import openai
from dotenv import load_dotenv
import os 
import shutil 
import sqlite3


load_dotenv()

openai.api_key = os.getenv("OPENAI_API_KEY")

CHROMA_PATH = "chroma"
SQL_DB_PATH = "real_estate_crm.db"

def init_sql_database():
    """Initialize SQL database tables for CRM data only"""
    print("\n📊 Initializing SQL Database...")
    
    conn = sqlite3.connect(SQL_DB_PATH)
    cursor = conn.cursor()
    
    # Clients table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            budget_min INTEGER,
            budget_max INTEGER,
            min_bedrooms INTEGER,
            min_bathrooms REAL,
            preferred_neighborhoods TEXT,
            must_have_features TEXT,
            notes TEXT,
            stage TEXT DEFAULT 'Lead',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Activities/Interactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER,
            activity_type TEXT,
            description TEXT,
            property_address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (client_id) REFERENCES clients(id)
        )
    ''')
    
    # Showings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS showings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER,
            property_address TEXT,
            scheduled_datetime TEXT,
            status TEXT DEFAULT 'Scheduled',
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (client_id) REFERENCES clients(id)
        )
    ''')
    
    conn.commit()
    conn.close()
    
    print(f"✅ SQL Database initialized at {SQL_DB_PATH}")
    print("   Tables created: clients, activities, showings")
    print("   (Properties will be pulled from Zillow API)")


def load_documents():
    loader = DirectoryLoader(
        "./data",
        glob = "**/*",
        loader_cls=UnstructuredFileLoader,
        loader_kwargs={"mode": "single"},
        show_progress=True,
    )
    documents = loader.load()
    print(f"Loaded {len(documents)} documents")
    return documents 

def split_text(documents):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100,
        length_function=len,
        add_start_index=True,
    )
    chunks = text_splitter.split_documents(documents)
    print (f"Split {len(documents )} documents into {len(chunks)} chunks")
    return chunks

def save_to_chroma(chunks: list[Document]):
    if os.path.exists(CHROMA_PATH):
        shutil.rmtree(CHROMA_PATH)
    db = Chroma.from_documents(
        chunks, OpenAIEmbeddings(), persist_directory=CHROMA_PATH
    )
    if not chunks:
        print("No chunks to save to Chroma.")
        return
    db.persist()
    print(f"Saved {len(chunks)} chunks to {CHROMA_PATH}")

def generate_data_store():
    documents = load_documents()
    chunks = split_text(documents)
    save_to_chroma(chunks)

def main():
    init_sql_database()
    generate_data_store()



if __name__ == "__main__":
    main()

