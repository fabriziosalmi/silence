#!/usr/bin/env python3
"""
Script to create GitHub issues from markdown files.

Usage:
    # Set GITHUB_TOKEN environment variable first
    export GITHUB_TOKEN="your_github_token_here"
    
    # Run the script
    python create_github_issues.py
    
    # Or create just one issue
    python create_github_issues.py issues_to_create/01-jinja2-xss-vulnerability.md
"""

import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

try:
    import requests
except ImportError:
    print("Error: requests library not installed")
    print("Install it with: pip install requests")
    sys.exit(1)


def parse_issue_file(file_path: Path) -> Dict[str, any]:
    """Parse a markdown issue file and extract title, labels, and body."""
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Extract frontmatter
    frontmatter_match = re.match(r'---\n(.*?)\n---\n(.*)', content, re.DOTALL)
    if not frontmatter_match:
        raise ValueError(f"Invalid format in {file_path}: missing frontmatter")
    
    frontmatter = frontmatter_match.group(1)
    body = frontmatter_match.group(2).strip()
    
    # Extract title
    title_match = re.search(r'title:\s*"([^"]+)"', frontmatter)
    if not title_match:
        raise ValueError(f"Invalid format in {file_path}: missing title")
    title = title_match.group(1)
    
    # Extract labels
    labels_match = re.search(r'labels:\s*\[(.*?)\]', frontmatter)
    labels = []
    if labels_match:
        labels_str = labels_match.group(1)
        labels = [label.strip().strip('"') for label in labels_str.split(',')]
    
    return {
        'title': title,
        'body': body,
        'labels': labels
    }


def create_github_issue(
    owner: str,
    repo: str,
    title: str,
    body: str,
    labels: List[str],
    token: str
) -> Optional[str]:
    """Create a GitHub issue using the GitHub API."""
    url = f"https://api.github.com/repos/{owner}/{repo}/issues"
    
    headers = {
        'Authorization': f'token {token}',
        'Accept': 'application/vnd.github.v3+json',
    }
    
    data = {
        'title': title,
        'body': body,
        'labels': labels
    }
    
    response = requests.post(url, json=data, headers=headers)
    
    if response.status_code == 201:
        issue_data = response.json()
        return issue_data['html_url']
    else:
        print(f"Error creating issue: {response.status_code}")
        print(f"Response: {response.text}")
        return None


def main():
    # Configuration
    OWNER = "fabriziosalmi"
    REPO = "silence"
    
    # Get GitHub token from environment
    token = os.getenv('GITHUB_TOKEN')
    if not token:
        print("Error: GITHUB_TOKEN environment variable not set")
        print("\nTo create a token:")
        print("1. Go to https://github.com/settings/tokens")
        print("2. Click 'Generate new token (classic)'")
        print("3. Select 'repo' scope")
        print("4. Generate and copy the token")
        print("5. Run: export GITHUB_TOKEN='your_token_here'")
        sys.exit(1)
    
    # Get issue files
    issues_dir = Path(__file__).parent / 'issues_to_create'
    
    if len(sys.argv) > 1:
        # Create specific issue
        issue_files = [Path(sys.argv[1])]
    else:
        # Create all issues
        issue_files = sorted(issues_dir.glob('*.md'))
    
    if not issue_files:
        print(f"No issue files found in {issues_dir}")
        sys.exit(1)
    
    print(f"Found {len(issue_files)} issue(s) to create\n")
    
    created_count = 0
    for issue_file in issue_files:
        print(f"Processing: {issue_file.name}")
        
        try:
            issue_data = parse_issue_file(issue_file)
            
            print(f"  Title: {issue_data['title']}")
            print(f"  Labels: {', '.join(issue_data['labels'])}")
            
            issue_url = create_github_issue(
                owner=OWNER,
                repo=REPO,
                title=issue_data['title'],
                body=issue_data['body'],
                labels=issue_data['labels'],
                token=token
            )
            
            if issue_url:
                print(f"  ✓ Created: {issue_url}\n")
                created_count += 1
            else:
                print(f"  ✗ Failed to create issue\n")
        
        except Exception as e:
            print(f"  ✗ Error: {e}\n")
    
    print(f"\nSummary: Created {created_count} out of {len(issue_files)} issues")


if __name__ == '__main__':
    main()
