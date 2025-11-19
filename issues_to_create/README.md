# GitHub Issues for Silence Project

This directory contains 10 pre-formatted GitHub issues ready to be created for the Silence project.

## Issues Summary

### Security Issues (4)
1. **HIGH**: Fix Jinja2 XSS Vulnerability in L1 Template Generator
2. **HIGH**: Replace MD5 Hash with Secure Alternative in Distributed Cache
3. **MEDIUM**: Make API Server Host Binding Configurable
4. **MEDIUM**: Pin HuggingFace Model Revisions in L2 LLM Generator

### Documentation (1)
5. **ENHANCEMENT**: Create Missing CONTRIBUTING.md File

### Build/Infrastructure (1)
6. **BUG**: Fix Dockerfile to Use pyproject.toml Instead of Missing requirements.txt

### Features (2)
7. **ENHANCEMENT**: Implement Missing CLI Module
9. **ENHANCEMENT**: Implement TODO Items in Core Components

### Code Quality (2)
8. **ENHANCEMENT**: Update Deprecated Ruff Configuration Format
10. **ENHANCEMENT**: Fix Import Sorting Issues

## How to Create These Issues

### Method 1: Using the Python Script (Recommended)

1. Install required dependency:
   ```bash
   pip install requests
   ```

2. Create a GitHub Personal Access Token:
   - Go to https://github.com/settings/tokens
   - Click "Generate new token (classic)"
   - Select the `repo` scope
   - Generate and copy the token

3. Set the token as an environment variable:
   ```bash
   export GITHUB_TOKEN="your_token_here"
   ```

4. Run the script to create all issues:
   ```bash
   python create_github_issues.py
   ```

   Or create a single issue:
   ```bash
   python create_github_issues.py issues_to_create/01-jinja2-xss-vulnerability.md
   ```

### Method 2: Using GitHub CLI

If you have [GitHub CLI](https://cli.github.com/) installed and authenticated:

```bash
# Create all issues
for file in issues_to_create/*.md; do
    # Extract title from frontmatter
    title=$(grep -oP 'title: "\K[^"]+' "$file")
    
    # Extract labels from frontmatter
    labels=$(grep -oP 'labels: \[\K[^\]]+' "$file" | tr -d '"' | tr ',' ' ')
    
    # Extract body (everything after the second ---)
    body=$(sed -n '/^---$/,/^---$/d; /^---$/,$p' "$file")
    
    # Create issue
    gh issue create --title "$title" --body "$body" --label "$labels"
done
```

### Method 3: Manual Creation

1. Go to https://github.com/fabriziosalmi/silence/issues/new
2. For each `.md` file in this directory:
   - Open the file
   - Copy the title from the frontmatter (between `---`)
   - Copy the body (everything after the second `---`)
   - Add the labels listed in the frontmatter
   - Click "Submit new issue"

## Issue Files

| File | Title | Priority | Labels |
|------|-------|----------|--------|
| 01-jinja2-xss-vulnerability.md | Security: Fix Jinja2 XSS Vulnerability | HIGH | security, bug, high-priority |
| 02-md5-hash-replacement.md | Security: Replace MD5 Hash | HIGH | security, enhancement, high-priority |
| 03-bind-all-interfaces.md | Security: Make API Server Host Configurable | MEDIUM | security, enhancement, medium-priority |
| 04-pin-huggingface-revisions.md | Security: Pin HuggingFace Model Revisions | MEDIUM | security, enhancement, medium-priority |
| 05-missing-contributing.md | Documentation: Create CONTRIBUTING.md | - | documentation, enhancement, good-first-issue |
| 06-missing-requirements-txt.md | Build: Fix Dockerfile | MEDIUM | bug, build, medium-priority |
| 07-missing-cli-module.md | Feature: Implement CLI Module | MEDIUM | enhancement, feature, medium-priority |
| 08-update-ruff-config.md | Code Quality: Update Ruff Config | LOW | enhancement, code-quality, low-priority, good-first-issue |
| 09-implement-todos.md | Code Quality: Implement TODOs | MEDIUM | enhancement, feature, medium-priority, technical-debt |
| 10-fix-import-sorting.md | Code Quality: Fix Import Sorting | - | enhancement, code-quality, good-first-issue |

## Analysis Methodology

These issues were identified through:
1. **Security Scanning**: Bandit security analysis
2. **Code Linting**: Ruff linter warnings
3. **Documentation Review**: Checking for referenced but missing files
4. **Configuration Review**: pyproject.toml and Dockerfile validation
5. **Code Review**: Manual inspection of TODO comments and code patterns

## Priority Recommendations

### Address Immediately (High Priority)
- Issue #1: Jinja2 XSS vulnerability (security risk)
- Issue #2: MD5 hash replacement (security best practice)

### Address Soon (Medium Priority)
- Issue #3: Configurable host binding
- Issue #4: Pin HuggingFace revisions
- Issue #6: Fix Dockerfile
- Issue #7: Implement CLI module
- Issue #9: Implement TODO items

### Address When Convenient (Low Priority)
- Issue #5: Create CONTRIBUTING.md (improves contributor experience)
- Issue #8: Update Ruff config (removes warnings)
- Issue #10: Fix import sorting (code quality)

## Good First Issues

These issues are marked as "good-first-issue" and are suitable for new contributors:
- Issue #5: Create CONTRIBUTING.md
- Issue #8: Update Ruff Config
- Issue #10: Fix Import Sorting
