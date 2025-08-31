#!/usr/bin/env python3
"""
SEC Financial Analyzer
======================

A Python tool that converts stock ticker symbols to SEC CIK numbers and fetches 
quarterly XBRL financial data from the SEC EDGAR database. Analyzes and compares 
two financial concepts across the last 5 years with automatic deduplication and 
consolidated reporting focus.

Author: [Your Name]
Version: 1.0.0
License: MIT
"""

import requests
from datetime import datetime
import sys

def get_cik_from_ticker(ticker_symbol):
    """
    Look up CIK from ticker symbol using SEC's company_tickers.json
    
    Args:
        ticker_symbol (str): Stock ticker symbol (e.g., 'AAPL', 'MSFT')
    
    Returns:
        str: 10-digit CIK string if found, None otherwise
    """
    url = "https://www.sec.gov/files/company_tickers.json"
    
    # Headers for SEC company tickers endpoint
    headers = {
        "User-Agent": "Individual Investor research@example.com",
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate"
    }
    
    try:
        print(f"Looking up CIK for ticker: {ticker_symbol}")
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        ticker_data = response.json()
        ticker_symbol = ticker_symbol.upper()
        
        for company in ticker_data.values():
            if company.get("ticker", "").upper() == ticker_symbol:
                cik = str(company["cik_str"]).zfill(10)
                company_name = company.get("title", "N/A")
                print(f"✅ Found {ticker_symbol}: {company_name} | CIK = {cik}")
                return cik
        
        return None
        
    except requests.RequestException as e:
        print(f"❌ Error fetching ticker data: {e}")
        return None
    except Exception as e:
        print(f"❌ Error processing ticker data: {e}")
        return None

def normalize_frame(frame_str):
    """
    Remove a trailing "I" if present, so that "CY2025Q1" and "CY2025Q1I" 
    are treated equivalently.
    
    Args:
        frame_str (str): Frame string from SEC data
    
    Returns:
        str: Normalized frame string
    """
    if frame_str and frame_str.endswith("I"):
        return frame_str[:-1]
    return frame_str

def fetch_concept_data(cik, concept, headers):
    """
    Fetch and process XBRL concept data for a given company and concept.
    
    Args:
        cik (str): 10-digit CIK number
        concept (str): XBRL concept name (e.g., 'Revenue', 'NetIncomeLoss')
        headers (dict): HTTP headers for SEC API requests
    
    Returns:
        list: Filtered quarterly data or None if failed
    """
    print(f"Fetching data for concept: {concept}...")
    url_concept = f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{concept}.json"
    response_concept = requests.get(url_concept, headers=headers)

    if response_concept.status_code != 200:
        print(f"❌ Failed to fetch concept data for '{concept}' and CIK {cik}. HTTP Status: {response_concept.status_code}")
        if response_concept.status_code == 404:
            print(f"   Concept '{concept}' may not exist for this company or may be named differently.")
        return None

    try:
        concept_data = response_concept.json()
    except Exception as e:
        print("❌ Failed to decode JSON for concept data:", e)
        return None

    # Extract unit data (usually USD for financial concepts)
    unit_data = []
    if "units" in concept_data:
        try:
            first_unit = next(iter(concept_data["units"].values()))
            unit_data = first_unit
            print(f"✅ Found {len(unit_data)} data points for {concept}")
        except Exception as e:
            print("❌ Error accessing unit data:", e)
            return None

    # Filter for quarterly items (10-Q filings) and consolidated (no segments) only
    filtered_data = [d for d in unit_data if d.get("form") == "10-Q" and not d.get("segment")]
    print(f"✅ Filtered to {len(filtered_data)} quarterly consolidated data points")

    return filtered_data

def process_data(data, cutoff_date):
    """
    Deduplicate data by normalized 'frame' and filter by filing date.
    
    Args:
        data (list): Raw concept data from SEC API
        cutoff_date (int): Earliest year to include in results
    
    Returns:
        dict: Processed unique data keyed by normalized frame
    """
    if not data:
        return {}
    
    unique_data = {}
    # Sort data descending by filing date
    for d in sorted(data, key=lambda x: x.get("filed", ""), reverse=True):
        try:
            filing_year = int(d.get("filed").split("-")[0])
            if filing_year >= cutoff_date:
                frame_key = d.get("frame")
                norm_frame_key = normalize_frame(frame_key)
                if norm_frame_key and norm_frame_key not in unique_data:
                    unique_data[norm_frame_key] = d
        except Exception as e:
            print(f"Skipping item due to missing or malformed filing date: {d}")
            continue
    return unique_data

def parse_frame(frame_str):
    """
    Parse the frame string (e.g., "CY2025Q1") into its components.
    
    Args:
        frame_str (str): Frame string from SEC data
    
    Returns:
        tuple: (year, quarter) as integers
    """
    # Normalize frame string before parsing
    frame_str = normalize_frame(frame_str)
    try:
        if frame_str.startswith("CY") and len(frame_str) >= 7:
            year = int(frame_str[2:6])
            quarter = int(frame_str[-1])
            return year, quarter
    except Exception:
        return (0, 0)
    return (0, 0)

def format_value(value):
    """
    Format numerical values for display with commas.
    
    Args:
        value: Value to format
    
    Returns:
        str: Formatted value string
    """
    if isinstance(value, (int, float)):
        return f"{value:,}"
    return "N/A"

def main():
    """
    Main function to run the SEC Financial Analyzer.
    """
    print("=" * 60)
    print("SEC Financial Analyzer")
    print("Convert ticker symbols to SEC financial data")
    print("=" * 60)
    
    # Get user information and inputs
    user_name = input("Please enter your Name (e.g., John Doe): ").strip()
    user_email = input("Please enter your Email (e.g., john.doe@example.com): ").strip()
    
    if not user_name or not user_email:
        print("❌ Name and email are required for SEC API compliance.")
        sys.exit(1)
    
    # Get ticker symbol and look up CIK
    ticker = input("Please enter the ticker symbol of the company (e.g., AAPL for Apple): ").strip()
    
    if not ticker:
        print("❌ Ticker symbol is required.")
        sys.exit(1)
    
    # Look up CIK from ticker
    cik = get_cik_from_ticker(ticker)
    
    if not cik:
        print(f"❌ Ticker symbol '{ticker}' not found.")
        print("Please verify the ticker symbol and try again.")
        sys.exit(1)
    
    # Get XBRL concepts
    print("\nCommon XBRL Concepts: Revenue, NetIncomeLoss, Assets, Liabilities, GrossProfit")
    concept1 = input("Please enter the first XBRL Concept: ").strip()
    concept2 = input("Please enter the second XBRL Concept: ").strip()
    
    if not concept1 or not concept2:
        print("❌ Both XBRL concepts are required.")
        sys.exit(1)
    
    # SEC API headers for financial data requests
    headers = {
        "User-Agent": f"{user_name} ({user_email})",
        "Accept-Encoding": "gzip, deflate",
        "Host": "data.sec.gov",
        "Connection": "keep-alive",
    }
    
    # Fetch company information
    print(f"\nFetching company information for CIK: {cik}...")
    url_entity = f"https://data.sec.gov/submissions/CIK{cik}.json"
    response_entity = requests.get(url_entity, headers=headers)
    
    if response_entity.status_code != 200:
        print(f"❌ Failed to fetch entity data for CIK {cik}. HTTP Status: {response_entity.status_code}")
        sys.exit(1)
    
    try:
        entity_data = response_entity.json()
    except Exception as e:
        print("❌ Failed to decode JSON for entity data:", e)
        sys.exit(1)
    
    entity_name = entity_data.get("name", "N/A")
    print(f"✅ Company: {entity_name}")
    
    # Fetch data for both concepts
    concept1_data = fetch_concept_data(cik, concept1, headers)
    concept2_data = fetch_concept_data(cik, concept2, headers)
    
    # Check if we got any data
    if concept1_data is None and concept2_data is None:
        print("❌ No data found for either concept. Please check the concept names.")
        sys.exit(1)
    
    # Calculate the cutoff date (5 years ago)
    cutoff_date = datetime.now().year - 5
    print(f"Filtering data from {cutoff_date} onwards...")
    
    # Process data
    concept1_unique_data = process_data(concept1_data, cutoff_date) if concept1_data else {}
    concept2_unique_data = process_data(concept2_data, cutoff_date) if concept2_data else {}
    
    print(f"Processed {len(concept1_unique_data)} unique frames for {concept1}")
    print(f"Processed {len(concept2_unique_data)} unique frames for {concept2}")
    
    # Display results
    print("\n" + "=" * 80)
    print(f"Restated Quarterly {concept1} and {concept2} for {entity_name}")
    print(f"Ticker: {ticker} | CIK: {cik}")
    print("Filtered: consolidated (no segment), deduplicated by 'frame', last 5 years")
    print("=" * 80)
    
    # Build a sorted set of frames based on normalized keys
    frames = set(list(concept1_unique_data.keys()) + list(concept2_unique_data.keys()))
    frames = sorted(frames, key=lambda x: parse_frame(x), reverse=True)
    
    if frames:
        print(f"{'Frame':<12} {concept1:<20} {concept2:<20}")
        print("-" * 60)
        for frame in frames:
            concept1_item = concept1_unique_data.get(frame, {})
            concept2_item = concept2_unique_data.get(frame, {})
            concept1_val = format_value(concept1_item.get('val'))
            concept2_val = format_value(concept2_item.get('val'))
            print(f"{frame:<12} {concept1_val:<20} {concept2_val:<20}")
    else:
        print(f"❌ No quarterly data found for '{concept1}' or '{concept2}' in the last 5 years.")
        print("This could mean:")
        print("- The company doesn't report these specific concepts")
        print("- The concept names are different (try variations like 'Revenues' vs 'Revenue')")
        print("- The company doesn't have 5 years of quarterly data")
    
    print("=" * 80)
    print("Analysis complete!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n❌ Program interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)