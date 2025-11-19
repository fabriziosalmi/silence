#!/bin/bash
#
# Script to create GitHub issues using GitHub CLI (gh)
#
# Prerequisites:
#   1. Install GitHub CLI: https://cli.github.com/
#   2. Authenticate: gh auth login
#
# Usage:
#   chmod +x create_issues_with_gh.sh
#   ./create_issues_with_gh.sh
#

set -e

OWNER="fabriziosalmi"
REPO="silence"
ISSUES_DIR="issues_to_create"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=========================================="
echo "GitHub Issue Creator for Silence Project"
echo "=========================================="
echo ""

# Check if gh is installed
if ! command -v gh &> /dev/null; then
    echo -e "${RED}Error: GitHub CLI (gh) is not installed${NC}"
    echo "Install it from: https://cli.github.com/"
    exit 1
fi

# Check if authenticated
if ! gh auth status &> /dev/null; then
    echo -e "${RED}Error: Not authenticated with GitHub${NC}"
    echo "Run: gh auth login"
    exit 1
fi

echo -e "${GREEN}✓ GitHub CLI is installed and authenticated${NC}"
echo ""

# Check if issues directory exists
if [ ! -d "$ISSUES_DIR" ]; then
    echo -e "${RED}Error: Issues directory not found: $ISSUES_DIR${NC}"
    exit 1
fi

# Function to extract value from frontmatter
extract_frontmatter() {
    local file=$1
    local key=$2
    grep -oP "$key:\s*\"\K[^\"]+(?=\")" "$file" || echo ""
}

# Function to extract labels array from frontmatter
extract_labels() {
    local file=$1
    # Extract labels array and format for gh CLI
    grep -oP 'labels:\s*\[\K[^\]]+' "$file" | tr -d '"' | tr ',' ','
}

# Function to extract body (everything after second ---)
extract_body() {
    local file=$1
    awk '/^---$/{++count; next} count>=2' "$file"
}

# Count total issues
total_issues=$(find "$ISSUES_DIR" -name "*.md" -not -name "README.md" | wc -l)
echo "Found $total_issues issue(s) to create"
echo ""

created=0
failed=0

# Process each issue file
for issue_file in "$ISSUES_DIR"/*.md; do
    # Skip README
    if [[ "$issue_file" == *"README.md" ]]; then
        continue
    fi
    
    filename=$(basename "$issue_file")
    echo -e "${YELLOW}Processing: $filename${NC}"
    
    # Extract metadata
    title=$(extract_frontmatter "$issue_file" "title")
    labels=$(extract_labels "$issue_file")
    body=$(extract_body "$issue_file")
    
    if [ -z "$title" ]; then
        echo -e "${RED}  ✗ Error: Could not extract title${NC}"
        ((failed++))
        continue
    fi
    
    echo "  Title: $title"
    echo "  Labels: $labels"
    
    # Create the issue
    if issue_url=$(gh issue create \
        --repo "$OWNER/$REPO" \
        --title "$title" \
        --body "$body" \
        --label "$labels" 2>&1); then
        echo -e "${GREEN}  ✓ Created: $issue_url${NC}"
        ((created++))
    else
        echo -e "${RED}  ✗ Failed: $issue_url${NC}"
        ((failed++))
    fi
    
    echo ""
    
    # Small delay to avoid rate limiting
    sleep 1
done

echo "=========================================="
echo -e "Summary: ${GREEN}$created created${NC}, ${RED}$failed failed${NC} out of $total_issues total"
echo "=========================================="

if [ $failed -gt 0 ]; then
    exit 1
fi
