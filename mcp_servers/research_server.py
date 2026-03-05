"""
MCP Research Server - Property search (Zillow) and company policy lookup tools.
"""
import http.client
import json
import os
import sqlite3
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

from dotenv import load_dotenv
from fastmcp import FastMCP
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings

load_dotenv()

# Paths relative to project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DB_PATH = PROJECT_ROOT / "real_estate_crm.db"
CHROMA_PATH = PROJECT_ROOT / "chroma"

# Chroma policy DB
embedding_function = OpenAIEmbeddings()
policy_db = Chroma(
    persist_directory=str(CHROMA_PATH),
    embedding_function=embedding_function,
)

mcp = FastMCP("Research")


def _search_zillow_api(
    location: str,
    listing_type: str = "forSale",
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    min_bedrooms: Optional[int] = None,
    max_bedrooms: Optional[int] = None,
    min_bathrooms: Optional[float] = None,
    max_bathrooms: Optional[float] = None,
    min_sqft: Optional[int] = None,
    max_sqft: Optional[int] = None,
    home_types: Optional[str] = None,
) -> str:
    """Internal helper function to call Zillow API via Hasdata."""
    if "," not in location:
        location = f"{location}, FL"

    query_params = {"keyword": location, "type": listing_type}
    if min_price is not None:
        query_params["price[min]"] = min_price
    if max_price is not None:
        query_params["price[max]"] = max_price
    if min_bedrooms is not None:
        query_params["beds[min]"] = min_bedrooms
    if max_bedrooms is not None:
        query_params["beds[max]"] = max_bedrooms
    if min_bathrooms is not None:
        query_params["baths[min]"] = float(min_bathrooms)
    if max_bathrooms is not None:
        query_params["baths[max]"] = float(max_bathrooms)
    if min_sqft is not None:
        query_params["squareFeet[min]"] = min_sqft
    if max_sqft is not None:
        query_params["squareFeet[max]"] = max_sqft
    if home_types:
        for i, home_type in enumerate(home_types.split(",")):
            query_params[f"homeTypes[{i}]"] = home_type.strip()

    query_string = urlencode(query_params)
    conn = None

    try:
        conn = http.client.HTTPSConnection("api.hasdata.com")
        headers = {
            "x-api-key": os.getenv("HASDATA_API_KEY", ""),
            "Content-Type": "application/json",
        }
        endpoint = f"/scrape/zillow/listing?{query_string}"
        conn.request("GET", endpoint, headers=headers)
        res = conn.getresponse()
        data = res.read()
        response_data = json.loads(data.decode("utf-8"))
        listings = response_data.get("properties", [])

        if not listings:
            return f"No properties found in {location} matching those criteria."

        output = f"Found {len(listings)} properties in {location}:\n\n"
        for i, listing in enumerate(listings[:10], 1):
            address = listing.get("address", "Address N/A")
            price = listing.get("price", "Price N/A")
            beds = listing.get("bedrooms", "?")
            baths = listing.get("bathrooms", "?")
            sqft = listing.get("livingArea", "?")
            url = listing.get("detailUrl", "")

            output += f"{i}. **{address}**\n"
            output += (
                f"   Price: ${price:,}\n"
                if isinstance(price, int)
                else f"   Price: {price}\n"
            )
            output += f"   {beds} bed, {baths} bath"
            if sqft != "?":
                output += f", {sqft} sqft"
            output += "\n"
            if url:
                output += f"   Link: https://www.zillow.com{url}\n"
            output += "\n"

        return output

    except Exception as e:
        return f"Error searching Zillow: {str(e)}"
    finally:
        if conn:
            conn.close()


@mcp.tool()
def search_zillow_listings(
    location: str,
    listing_type: str = "forSale",
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    min_bedrooms: Optional[int] = None,
    max_bedrooms: Optional[int] = None,
    min_bathrooms: Optional[float] = None,
    max_bathrooms: Optional[float] = None,
    min_sqft: Optional[int] = None,
    max_sqft: Optional[int] = None,
    home_types: Optional[str] = None,
) -> str:
    """
    Search Zillow for real estate listings based on criteria.

    Use for general property searches. Provide location (city, state) and optional
    filters: price range, bedrooms, bathrooms, sqft, home types (e.g. "HOUSE,CONDO").
    """
    return _search_zillow_api(
        location,
        listing_type,
        min_price,
        max_price,
        min_bedrooms,
        max_bedrooms,
        min_bathrooms,
        max_bathrooms,
        min_sqft,
        max_sqft,
        home_types,
    )


@mcp.tool()
def search_properties_for_client(client_name: str) -> str:
    """
    Search Zillow for properties matching a client's CRM preferences.
    Automatically pulls their budget, bedroom requirements, and preferred locations.

    Use this when asked to "find properties for [client name]"
    """
    conn = sqlite3.connect(str(SQL_DB_PATH))
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT preferred_neighborhoods, budget_max, budget_min,
               min_bedrooms, min_bathrooms
        FROM clients
        WHERE LOWER(name) LIKE LOWER(?)
    """,
        (f"%{client_name}%",),
    )
    result = cursor.fetchone()
    conn.close()

    if not result:
        return f"Client '{client_name}' not found in CRM. Create their profile first."

    neighborhoods, budget_max, budget_min, min_beds, min_baths = result
    neighborhoods_list = json.loads(neighborhoods) if neighborhoods else []
    location = neighborhoods_list[0] if neighborhoods_list else "Miami, FL"

    return _search_zillow_api(
        location=location,
        max_price=budget_max,
        min_price=budget_min,
        min_bedrooms=min_beds,
        min_bathrooms=min_baths,
    )


@mcp.tool()
def search_company_policies(query: str, min_score: float = 0.6) -> str:
    """
    Search company policies, procedures, neighborhood guides, and documentation.

    Use this for questions about:
    - Home buying/selling process
    - Company policies
    - Neighborhood information
    - HOA rules
    """
    results = policy_db.similarity_search_with_relevance_scores(query, k=5)
    filtered = [doc.page_content for doc, score in results if score >= min_score]

    if not filtered:
        return "No relevant policy information found."

    return "\n\n---\n\n".join(filtered)


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8002)
