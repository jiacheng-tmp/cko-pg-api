#!/usr/bin/env python3
"""
Manual test runner for Payment Gateway API.

This script reads JSON request files from the 'requests/' directory
and sends them to the running API server for manual testing.

Usage:
    python runner.py [--url BASE_URL] [--dir REQUESTS_DIR]

Example:
    python runner.py --url http://localhost:8000

Request files should be named with prefixes indicating the endpoint:
    create_*.json      -> POST /payments (create payment)
    execute_*.json     -> POST /payments/{payment_id}/pay (execute payment)
    cancel_*.json      -> POST /payments/{payment_id}/cancel (cancel payment)
    get_*.json         -> GET /payments/{payment_id} (get payment status)

For execute, cancel, and get requests, include 'payment_id' in the JSON.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional
import requests
import time


class APIClient:
    """Client for making HTTP requests to the Payment Gateway API."""

    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        # Configure retries for transient failures
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry

        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def create_payment(self, data: Dict[str, Any]) -> requests.Response:
        """POST /payments - Create a payment (without card details)."""
        return self.session.post(
            f"{self.base_url}/payments",
            json=data,
            timeout=10,
        )

    def execute_payment(self, payment_id: str, data: Dict[str, Any]) -> requests.Response:
        """POST /payments/{payment_id}/pay - Execute payment with card details."""
        return self.session.post(
            f"{self.base_url}/payments/{payment_id}/pay",
            json=data,
            timeout=10,
        )

    def cancel_payment(self, payment_id: str, data: Dict[str, Any]) -> requests.Response:
        """POST /payments/{payment_id}/cancel - Cancel a payment."""
        return self.session.post(
            f"{self.base_url}/payments/{payment_id}/cancel",
            json=data,
            timeout=10,
        )

    def get_payment(self, payment_id: str) -> requests.Response:
        """GET /payments/{payment_id} - Retrieve payment status."""
        return self.session.get(
            f"{self.base_url}/payments/{payment_id}",
            timeout=10,
        )

    def ping(self) -> requests.Response:
        """GET / - Health check."""
        return self.session.get(f"{self.base_url}/", timeout=5)


def process_request_file(client: APIClient, filepath: Path, context: Dict[str, Any],
                         dry_run: bool = False, verbose: bool = False) -> Dict[str, Any]:
    """
    Process a single request file.

    Args:
        client: APIClient instance
        filepath: Path to JSON request file
        context: Dictionary to store state between requests (e.g., payment_id)
        dry_run: If True, only show what would be sent without making requests
        verbose: If True, show detailed information

    Returns:
        Updated context with any new state from this request
    """
    print(f"\n{'='*60}")
    print(f"Processing: {filepath.name}")
    print(f"{'='*60}")

    # Read and parse JSON file
    try:
        with open(filepath, 'r') as f:
            content = f.read().strip()

        # Handle empty files
        if not content:
            print(f"  ⚠️  File is empty, skipping")
            return context

        data = json.loads(content)

        if verbose:
            print(f"  Request data: {json.dumps(data, indent=2)}")
    except json.JSONDecodeError as e:
        print(f"  ❌ Invalid JSON: {e}")
        return context
    except Exception as e:
        print(f"  ❌ Error reading file: {e}")
        return context

    # Determine request type from filename
    filename = filepath.name.lower()

    try:
        if filename.startswith("create_"):
            # Create payment request
            print(f"  📝 Creating payment...")

            if dry_run:
                print(f"  🚧 DRY RUN: Would POST to {client.base_url}/payments")
                print(f"     With data: {json.dumps(data, indent=4)}")
                # Simulate a successful response for context
                mock_payment_id = "dry_run_mock_payment_id"
                context["last_payment_id"] = mock_payment_id
                print(f"  ✅ (Dry run) Payment would be created")
                print(f"     Mock Payment ID: {mock_payment_id}")
            else:
                response = client.create_payment(data)
                if response.status_code == 201:
                    response_data = response.json()
                    payment_id = response_data.get("payment_id")
                    if payment_id:
                        context["last_payment_id"] = payment_id
                        print(f"  ✅ Payment created successfully")
                        print(f"     Payment ID: {payment_id}")
                        print(f"     Status: {response_data.get('status')}")
                        print(f"     Amount: {response_data.get('amount')} {response_data.get('currency')}")
                        if verbose:
                            print(f"     Full response: {json.dumps(response_data, indent=2)}")
                    else:
                        print(f"  ⚠️  Created but no payment_id in response")
                else:
                    print(f"  ❌ Failed to create payment: {response.status_code}")
                    print(f"     Response: {response.text}")

        elif filename.startswith("execute_"):
            # Execute payment request
            payment_id = data.pop("payment_id", context.get("last_payment_id"))
            if not payment_id:
                print(f"  ❌ No payment_id found. Provide in JSON or run create first.")
                return context

            print(f"  ▶️  Executing payment {payment_id}...")
            response = client.execute_payment(payment_id, data)

            if response.status_code == 200:
                response_data = response.json()
                print(f"  ✅ Payment executed successfully")
                print(f"     Status: {response_data.get('status')}")
                print(f"     Last 4 digits: {response_data.get('last_four_card_digits')}")
            else:
                print(f"  ❌ Failed to execute payment: {response.status_code}")
                print(f"     Response: {response.text}")

        elif filename.startswith("cancel_"):
            # Cancel payment request
            payment_id = data.pop("payment_id", context.get("last_payment_id"))
            if not payment_id:
                print(f"  ❌ No payment_id found. Provide in JSON or run create first.")
                return context

            print(f"  🚫 Cancelling payment {payment_id}...")
            response = client.cancel_payment(payment_id, data)

            if response.status_code == 200:
                response_data = response.json()
                print(f"  ✅ Payment cancelled successfully")
                print(f"     Status: {response_data.get('status')}")
            else:
                print(f"  ❌ Failed to cancel payment: {response.status_code}")
                print(f"     Response: {response.text}")

        elif filename.startswith("get_"):
            # Get payment status request
            payment_id = data.get("payment_id", context.get("last_payment_id"))
            if not payment_id:
                print(f"  ❌ No payment_id found. Provide in JSON or run create first.")
                return context

            print(f"  📋 Getting payment status for {payment_id}...")
            response = client.get_payment(payment_id)

            if response.status_code == 200:
                response_data = response.json()
                print(f"  ✅ Payment status retrieved")
                print(f"     Payment ID: {response_data.get('payment_id')}")
                print(f"     Status: {response_data.get('status')}")
                print(f"     Amount: {response_data.get('amount')} {response_data.get('currency')}")
                print(f"     Created: {response_data.get('created_at')}")
            elif response.status_code == 404:
                print(f"  ❌ Payment not found: {payment_id}")
            else:
                print(f"  ❌ Failed to get payment: {response.status_code}")
                print(f"     Response: {response.text}")

        elif filename == "ping.json":
            # Health check
            print(f"  🏓 Pinging API...")
            response = client.ping()

            if response.status_code == 200:
                response_data = response.json()
                print(f"  ✅ API is healthy")
                print(f"     Response: {response_data}")
            else:
                print(f"  ❌ API ping failed: {response.status_code}")
                print(f"     Response: {response.text}")

        else:
            print(f"  ⚠️  Unknown request type. Filename should start with: create_, execute_, cancel_, get_, or be ping.json")
            print(f"     Skipping file.")

    except requests.exceptions.ConnectionError:
        print(f"  ❌ Connection error. Is the API server running at {client.base_url}?")
    except requests.exceptions.Timeout:
        print(f"  ❌ Request timeout")
    except Exception as e:
        print(f"  ❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()

    return context


def main():
    parser = argparse.ArgumentParser(description="Manual test runner for Payment Gateway API")
    parser.add_argument("--url", default="http://localhost:8000",
                       help="Base URL of the API server (default: http://localhost:8000)")
    parser.add_argument("--dir", default="requests",
                       help="Directory containing request JSON files (default: requests)")
    parser.add_argument("--single", metavar="FILE",
                       help="Process a single file instead of all files in directory")
    parser.add_argument("--dry-run", action="store_true",
                       help="Show what would be sent without making actual requests")
    parser.add_argument("--verbose", action="store_true",
                       help="Show detailed information about requests and responses")

    args = parser.parse_args()

    # Determine requests directory
    script_dir = Path(__file__).parent
    requests_dir = script_dir / args.dir

    if not requests_dir.exists():
        print(f"Requests directory not found: {requests_dir}")
        print(f"Creating empty directory...")
        requests_dir.mkdir(parents=True, exist_ok=True)
        print(f"Please add JSON request files to: {requests_dir}")
        print(f"\nExample files:")
        print(f"  create_payment.json - Create a payment")
        print(f"  execute_payment.json - Execute a payment (include payment_id)")
        print(f"  get_status.json - Get payment status (include payment_id)")
        print(f"  ping.json - Health check")
        return

    # Create API client
    client = APIClient(args.url)

    # Test connection first
    print(f"Testing connection to {args.url}...")
    try:
        ping_response = client.ping()
        if ping_response.status_code == 200:
            print(f"✅ Connected to API: {ping_response.json()}")
        else:
            print(f"⚠️  API returned unexpected status: {ping_response.status_code}")
            print(f"   Response: {ping_response.text}")
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to {args.url}")
        print(f"   Make sure the API server is running: make run")
        return

    # Process files
    context = {}  # Store state between requests (e.g., last payment_id)

    if args.single:
        # Process single file
        filepath = requests_dir / args.single
        if not filepath.exists():
            print(f"File not found: {filepath}")
            return
        process_request_file(client, filepath, context)
    else:
        # Process all JSON files in directory, sorted by name
        json_files = sorted(requests_dir.glob("*.json"))

        if not json_files:
            print(f"No JSON files found in {requests_dir}")
            print(f"\nExample file structure:")
            print(f"1. create_payment.json:")
            print(json.dumps({
                "account_id": "12345678-1234-4678-9234-567812345678",
                "request_id": "87654321-4321-4765-b321-876543210987",
                "amount": 1000,
                "currency": "GBP",
                "description": "Test payment",
                "metadata": {"order_id": "123"}
            }, indent=2))
            print(f"\n2. execute_payment.json:")
            print(json.dumps({
                "payment_id": "REPLACE_WITH_ACTUAL_ID",
                "account_id": "12345678-1234-4678-9234-567812345678",
                "request_id": "87654321-4321-4765-b321-876543210987",
                "payment_method": "card",
                "card_details": {
                    "card_number": "4111111111111111",
                    "expiry_month": 12,
                    "expiry_year": 2026,
                    "cvv": "123"
                }
            }, indent=2))
            return

        print(f"Found {len(json_files)} request file(s):")
        for i, filepath in enumerate(json_files, 1):
            print(f"  {i}. {filepath.name}")

        print(f"\nStarting processing...")
        time.sleep(1)  # Brief pause

        for filepath in json_files:
            context = process_request_file(client, filepath, context)

        print(f"\n{'='*60}")
        print(f"Processing complete!")
        if context.get("last_payment_id"):
            print(f"Last payment ID: {context['last_payment_id']}")
        print(f"{'='*60}")


if __name__ == "__main__":
    main()