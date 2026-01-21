**Universal MCP Server Scanner** - Discover tools, resources, and prompts from any Model Context Protocol (MCP) server without predefined configurations.

***

## 🚀 Features

- ** Universal Scanner** - Scan ANY MCP server without predefined configurations
- ** NPM Package Support** - Directly scan NPM packages via `npx`
- ** Metadata Inspector** - Fetch package info from NPM registry without installation
- ** Cache Management** - Built-in NPX cache cleanup to prevent bloat
- ** Export Results** - Save scan results in JSON format
- ** Clean Output** - Beautiful terminal output with emojis and colors
- ** Fast \& Efficient** - Async operations with configurable timeouts
- ** Token Support** - Flexible authentication token handling


## 📋 Table of Contents

- [Installation](#installation)
- [Quick Start](#quick-start)
- [Commands](#commands)
- [Usage Examples](#usage-examples)
- [Configuration](#configuration)
- [Output Formats](#output-formats)
- [Cleanup](#cleanup)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)


## 🔧 Installation

### Prerequisites

- Python 3.8 or higher
- Node.js and npm (for NPM package scanning)
- pip


### Install Dependencies

```bash
# Clone the repository
git clone https://github.com/yourusername/mcp-extractor.git
cd mcp-extractor

# Install Python dependencies
pip install mcp httpx

# Make the script executable
chmod +x scan_cli.py
```


### Optional: Install Globally

```bash
# Create a symlink (Linux/macOS)
sudo ln -s $(pwd)/scan_cli.py /usr/local/bin/mcp-extractor

# Or add to PATH
echo 'export PATH="$PATH:'$(pwd)'"' >> ~/.bashrc
source ~/.bashrc

# Now use it anywhere
mcp-extractor --version
```


## 🚦 Quick Start

### Scan an NPM Package

```bash
# Scan Sentry MCP server
./scan_cli.py scan --package @sentry/mcp-server --token YOUR_TOKEN --list-tools

# Scan Notion MCP server
./scan_cli.py scan --package @notionhq/mcp-server --token YOUR_TOKEN --list-tools

# Scan GitHub MCP server
./scan_cli.py scan --package @github/mcp-server --token YOUR_TOKEN --list-resources
```


### Inspect Before Scanning

```bash
# Check package metadata without installing
./scan_cli.py inspect --package @sentry/mcp-server
```


### Custom Server

```bash
# Scan a local server
./scan_cli.py scan --command "python my_server.py" --name my-server --list-tools
```


## 📖 Commands

### `scan` - Scan MCP Server

Scan an MCP server to discover tools, resources, and prompts.

```bash
mcp-extractor scan [OPTIONS]
```

**Options:**


| Option | Description | Example |
| :-- | :-- | :-- |
| `--package`, `-p` | NPM package name | `--package @sentry/mcp-server` |
| `--command`, `-c` | Custom command to run server | `--command "python server.py"` |
| `--url`, `-u` | Remote server URL (future) | `--url https://mcp.example.com` |
| `--token`, `-t` | Authentication token | `--token sntrys_xxx` |
| `--token-arg` | Token argument format | `--token-arg=access-token` |
| `--name`, `-n` | Custom server name | `--name my-server` |
| `--server-args` | Additional server arguments | `--server-args --host example.com` |
| `--list-tools` | List all discovered tools |  |
| `--list-resources` | List all discovered resources |  |
| `--list-prompts` | List all discovered prompts |  |
| `--output`, `-o` | Export to JSON file | `--output results.json` |
| `--json` | JSON output to stdout |  |
| `--timeout` | Connection timeout (seconds) | `--timeout 30` |
| `--verbose`, `-v` | Verbose output |  |
| `--cleanup` | Clean NPX cache after scan |  |

### `inspect` - Inspect Package Metadata

Fetch package information from NPM registry without installing.

```bash
mcp-extractor inspect --package @sentry/mcp-server
```

**Output:**

- Package name and version
- Description
- Repository URL
- Possible tools extracted from README


### `cleanup` - Clean NPX Cache

Remove NPX cache to free disk space.

```bash
# Interactive cleanup
mcp-extractor cleanup

# Force cleanup without confirmation
mcp-extractor cleanup --force
```


## 💡 Usage Examples

### Basic Scanning

```bash
# Scan with auto-detected token format
./scan_cli.py scan --package @sentry/mcp-server --token sntrys_YOUR_TOKEN

# Scan with custom token argument
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token YOUR_TOKEN \
  --token-arg=access-token

# Scan and list everything
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token YOUR_TOKEN \
  --list-tools \
  --list-resources \
  --list-prompts
```


### Using Environment Variables

```bash
# Set token as environment variable
export SENTRY_ACCESS_TOKEN=sntrys_YOUR_TOKEN

# Pass to server (if server reads from env)
./scan_cli.py scan --package @sentry/mcp-server --token $SENTRY_ACCESS_TOKEN
```


### Export and Processing

```bash
# Export to JSON
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token YOUR_TOKEN \
  --output sentry_scan.json

# JSON to stdout and pipe to jq
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token YOUR_TOKEN \
  --json | jq '.[] | .tools[].name'

# Export and cleanup
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token YOUR_TOKEN \
  --output results.json \
  --cleanup
```


### Custom Servers

```bash
# Local Python server
./scan_cli.py scan \
  --command "python local_server.py" \
  --name calculator \
  --list-tools

# Node.js server with args
./scan_cli.py scan \
  --command "node server.js" \
  --name my-server \
  --server-args --port 3000 --debug \
  --list-tools

# With authentication
./scan_cli.py scan \
  --command "python secure_server.py" \
  --token YOUR_TOKEN \
  --token-arg=api-key \
  --name secure-server
```


### Inspect First, Then Scan

```bash
# Step 1: Check package info
./scan_cli.py inspect --package @sentry/mcp-server

# Step 2: If it looks good, scan it
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token YOUR_TOKEN \
  --list-tools
```


### Batch Processing

```bash
#!/bin/bash
# scan_all.sh - Scan multiple servers

SERVERS=(
  "@sentry/mcp-server:$SENTRY_TOKEN"
  "@notionhq/mcp-server:$NOTION_TOKEN"
  "@github/mcp-server:$GITHUB_TOKEN"
)

for entry in "${SERVERS[@]}"; do
  IFS=':' read -r package token <<< "$entry"
  echo "Scanning $package..."
  
  ./scan_cli.py scan \
    --package "$package" \
    --token "$token" \
    --output "${package//\//_}_results.json" \
    --list-tools
done
```


## ⚙️ Configuration

### Token Management

The tool supports multiple token input methods:

1. **Command-line argument**: `--token YOUR_TOKEN`
2. **Environment variable**: Set and reference in command
3. **Auto-detection**: Default to `--access-token` format

### Token Argument Formats

Different servers use different token argument names:

```bash
# Sentry
--token-arg=access-token

# Notion
--token-arg=api-key

# GitHub
--token-arg=token

# Custom
--token-arg=custom-auth-header
```


## 📊 Output Formats

### Text Output (Default)

```
================================================================================
🔍 MCP Extractor v2.0.0 - Universal Scanner
================================================================================

ℹ️  Scanning: mcp-server
✅  Connected
✅  Found 16 tools

================================================================================
📊 Scan Results
================================================================================

✅ mcp-server
   Tools: 16
   Resources: 3
   Prompts: 2
   Scan time: 2.34s

   🔧 Tools:
      • list_projects: List all projects in the organization
      • list_issues: List issues for a project
      • get_issue: Get detailed information about an issue
      ...
```


### JSON Output

```json
{
  "mcp-server": {
    "connection_success": true,
    "scan_time": 2.34,
    "tools": [
      {
        "name": "list_projects",
        "description": "List all projects in the organization",
        "parameters": {
          "organization": {
            "type": "string",
            "description": "Organization slug",
            "required": true
          }
        },
        "source": "live_connection",
        "confidence": 1.0
      }
    ],
    "resources": [...],
    "prompts": [...],
    "error": null
  }
}
```


## 🧹 Cleanup

NPX caches packages which can accumulate over time.

### Check Cache Size

```bash
./scan_cli.py cleanup
```


### Clean Cache

```bash
# Interactive
./scan_cli.py cleanup

# Force (no confirmation)
./scan_cli.py cleanup --force

# Auto-cleanup after scan
./scan_cli.py scan --package @sentry/mcp-server --token xxx --cleanup
```


### Manual Cleanup

```bash
# Remove NPX cache directory
rm -rf ~/.npm/_npx

# Or use npm command
npx clear-npx-cache
```


## 🐛 Troubleshooting

### Connection Timeout

```bash
# Increase timeout (default: 10s)
./scan_cli.py scan --package @server/mcp --token xxx --timeout 30
```


### Token Not Working

```bash
# Check token format
./scan_cli.py scan \
  --package @server/mcp \
  --token xxx \
  --token-arg=access-token \
  --verbose
```


### NPX Package Not Found

```bash
# Verify package exists
npm view @sentry/mcp-server

# Try with version
./scan_cli.py scan --package @sentry/mcp-server@latest --token xxx
```


### Verbose Mode

```bash
# Enable detailed logging
./scan_cli.py scan --package @server/mcp --token xxx --verbose
```


## 🎯 Common Use Cases

### CI/CD Integration

```yaml
# .github/workflows/scan-mcp.yml
name: Scan MCP Servers

on: [push]

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Scan Sentry MCP
        run: |
          ./scan_cli.py scan \
            --package @sentry/mcp-server \
            --token ${{ secrets.SENTRY_TOKEN }} \
            --output sentry_scan.json
      - name: Upload results
        uses: actions/upload-artifact@v2
        with:
          name: scan-results
          path: sentry_scan.json
```


### Documentation Generation

```bash
# Scan and generate markdown docs
./scan_cli.py scan \
  --package @sentry/mcp-server \
  --token $TOKEN \
  --json | jq -r '.[] | .tools[] | "## \(.name)\n\n\(.description)\n"' > docs.md
```


### Testing Server Changes

```bash
# Before changes
./scan_cli.py scan --command "python server.py" -o before.json

# After changes
./scan_cli.py scan --command "python server.py" -o after.json

# Compare
diff before.json after.json
```


## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

### Development Setup

```bash
# Clone and setup
git clone https://github.com/yourusername/mcp-extractor.git
cd mcp-extractor

# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/
```


## 📝 License

MIT License - see LICENSE file for details

## 🔗 Links

- [Model Context Protocol Documentation](https://modelcontextprotocol.io)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [Report Issues](https://github.com/yourusername/mcp-extractor/issues)


## ⭐ Star History

If you find this tool useful, please consider giving it a star!

***

