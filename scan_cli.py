#!/usr/bin/env python3
"""
mcp-extractor - Universal MCP server scanner
Scan any MCP server without predefined configurations
"""

import asyncio
import json
import argparse
import sys
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
import os
import tempfile
from datetime import datetime

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


__version__ = "2.0.0"


@dataclass
class MCPTool:
    """Represents an MCP tool."""
    name: str
    description: str
    parameters: Dict[str, Any]
    source: str
    confidence: float


@dataclass
class MCPResource:
    """Represents an MCP resource."""
    uri: str
    name: str
    description: str
    source: str


@dataclass
class MCPPrompt:
    """Represents an MCP prompt."""
    name: str
    description: str
    source: str


class NPMPackageMetadata:
    """Fetch NPM package metadata without installing."""
    
    @staticmethod
    async def fetch_package_info(package_name: str) -> Optional[Dict[str, Any]]:
        """
        Fetch package.json from NPM registry without installing.
        
        Args:
            package_name: NPM package name (e.g., "@sentry/mcp-server")
        
        Returns:
            Package metadata dict or None
        """
        try:
            import httpx
            
            # Normalize package name for registry
            registry_name = package_name.replace("@", "%40")
            url = f"https://registry.npmjs.org/{registry_name}"
            
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    latest_version = data.get("dist-tags", {}).get("latest", "")
                    
                    return {
                        "name": package_name,
                        "version": latest_version,
                        "description": data.get("description", ""),
                        "repository": data.get("repository", {}),
                        "readme": data.get("readme", "")
                    }
        except Exception as e:
            print(f"⚠️  Could not fetch package metadata: {e}")
        
        return None
    
    @staticmethod
    def extract_tools_from_readme(readme: str) -> List[Dict[str, str]]:
        """Extract tool information from README."""
        import re
        
        tools = []
        
        # Look for tool sections
        tool_section = re.search(
            r'##\s*(?:Tools|Available Tools|Features)\s*\n(.*?)(?=##|\Z)',
            readme,
            re.IGNORECASE | re.DOTALL
        )
        
        if tool_section:
            section = tool_section.group(1)
            # Extract bullet points or numbered lists
            matches = re.findall(r'[-*]\s*`?(\w+)`?\s*[-:]?\s*(.*?)(?:\n|$)', section)
            
            for name, desc in matches:
                if len(name) > 2:
                    tools.append({"name": name, "description": desc.strip()})
        
        return tools


class NPXCleaner:
    """Clean up NPX cache to prevent buildup."""
    
    @staticmethod
    def get_npx_cache_dir() -> Optional[Path]:
        """Get NPX cache directory."""
        # NPX cache is typically in ~/.npm/_npx
        npm_cache = Path.home() / ".npm" / "_npx"
        if npm_cache.exists():
            return npm_cache
        return None
    
    @staticmethod
    def clean_cache(package_name: Optional[str] = None) -> None:
        """
        Clean NPX cache.
        
        Args:
            package_name: Specific package to clean, or None for all
        """
        cache_dir = NPXCleaner.get_npx_cache_dir()
        
        if not cache_dir:
            print("ℹ️  No NPX cache found")
            return
        
        if package_name:
            # Clean specific package
            print(f"⚠️  Cleaning specific packages requires manual cache clear")
            print(f"   Run: npx clear-npx-cache")
        else:
            # Clean entire cache
            try:
                shutil.rmtree(cache_dir)
                print("✅ NPX cache cleaned")
            except Exception as e:
                print(f"❌ Failed to clean cache: {e}")
    
    @staticmethod
    def get_cache_size() -> str:
        """Get cache size."""
        cache_dir = NPXCleaner.get_npx_cache_dir()
        
        if not cache_dir:
            return "0 MB"
        
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(cache_dir):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                try:
                    total_size += os.path.getsize(filepath)
                except:
                    pass
        
        # Convert to MB
        size_mb = total_size / (1024 * 1024)
        return f"{size_mb:.2f} MB"


class MCPExtractorCLI:
    """Universal MCP Extractor CLI."""
    
    # Default config locations for auto-discovery
    CONFIG_LOCATIONS = [
        "~/.config/Claude/claude_desktop_config.json",
        "~/.vscode/mcp.json",
        "~/.cursor/mcp.json",
        "~/.windsurf/mcp.json",
        "~/.config/mcp.json",
        "./mcp.json",
    ]
    
    def __init__(self, args):
        """Initialize CLI with parsed arguments."""
        self.args = args
        self.verbose = args.verbose
        self.timeout = args.timeout
    
    def log(self, message: str, level: str = "info") -> None:
        """Log message based on verbosity."""
        if level == "debug" and not self.verbose:
            return
        
        icons = {
            "info": "ℹ️",
            "success": "✅",
            "error": "❌",
            "warning": "⚠️",
            "debug": "🔍"
        }
        
        icon = icons.get(level, "•")
        print(f"{icon}  {message}")
    
    async def scan_server(self, server_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Scan a single server.
        
        Args:
            server_config: Server configuration with type, command, args, etc.
        
        Returns:
            Scan results
        """
        results = {
            "server_name": server_config.get("name", "unknown"),
            "connection_success": False,
            "tools": [],
            "resources": [],
            "prompts": [],
            "error": None,
            "scan_time": None
        }
        
        start_time = datetime.now()
        session = None
        context = None
        
        try:
            server_type = server_config.get("type", "stdio")
            
            if server_type == "remote":
                # Remote URL connection (HTTP/SSE)
                self.log(f"Remote connections not yet implemented", "error")
                results["error"] = "Remote connections not yet implemented"
                return results
            
            # Stdio connection
            command = server_config.get("command")
            args_list = server_config.get("args", [])
            env = server_config.get("env", {})
            
            if not command:
                results["error"] = "No command specified"
                return results
            
            self.log(f"Scanning: {results['server_name']}", "info")
            if self.verbose:
                self.log(f"  Command: {command} {' '.join(args_list)}", "debug")
            
            # Build environment
            full_env = os.environ.copy()
            full_env.update(env)
            
            server_params = StdioServerParameters(
                command=command,
                args=args_list,
                env=full_env
            )
            
            # Connect with timeout
            context = stdio_client(server_params)
            read, write = await asyncio.wait_for(
                context.__aenter__(),
                timeout=self.timeout
            )
            session = ClientSession(read, write)
            await session.__aenter__()
            await session.initialize()
            
            results["connection_success"] = True
            self.log(f"  Connected", "success")
            
            # Discover tools
            try:
                tools_response = await session.list_tools()
                for tool in tools_response.tools:
                    tool_data = MCPTool(
                        name=tool.name,
                        description=tool.description or "",
                        parameters=self._extract_parameters(tool),
                        source="live_connection",
                        confidence=1.0
                    )
                    results["tools"].append(tool_data)
                
                self.log(f"  Found {len(results['tools'])} tools", "success")
            except Exception as e:
                self.log(f"  Tool discovery failed: {e}", "warning")
            
            # Discover resources
            try:
                resources_response = await session.list_resources()
                for resource in resources_response.resources:
                    resource_data = MCPResource(
                        uri=str(resource.uri),
                        name=resource.name,
                        description=resource.description or "",
                        source="live_connection"
                    )
                    results["resources"].append(resource_data)
                
                self.log(f"  Found {len(results['resources'])} resources", "success")
            except Exception as e:
                self.log(f"  Resource discovery failed: {e}", "warning")
            
            # Discover prompts
            try:
                prompts_response = await session.list_prompts()
                for prompt in prompts_response.prompts:
                    prompt_data = MCPPrompt(
                        name=prompt.name,
                        description=prompt.description or "",
                        source="live_connection"
                    )
                    results["prompts"].append(prompt_data)
                
                self.log(f"  Found {len(results['prompts'])} prompts", "success")
            except Exception as e:
                self.log(f"  Prompt discovery failed: {e}", "warning")
        
        except asyncio.TimeoutError:
            results["error"] = f"Connection timeout after {self.timeout}s"
            self.log(f"  Timeout", "error")
        except Exception as e:
            results["error"] = str(e)
            self.log(f"  Error: {e}", "error")
            if self.verbose:
                import traceback
                traceback.print_exc()
        
        finally:
            try:
                if session:
                    await session.__aexit__(None, None, None)
                if context:
                    await context.__aexit__(None, None, None)
            except:
                pass
        
        results["scan_time"] = (datetime.now() - start_time).total_seconds()
        return results
    
    @staticmethod
    def _extract_parameters(tool) -> Dict[str, Any]:
        """Extract parameters from tool schema."""
        if not hasattr(tool, 'inputSchema') or not tool.inputSchema:
            return {}
        
        params = tool.inputSchema.get('properties', {})
        required = tool.inputSchema.get('required', [])
        
        return {
            param_name: {
                "type": param_info.get('type', 'any'),
                "description": param_info.get('description', ''),
                "required": param_name in required
            }
            for param_name, param_info in params.items()
        }
    
    def _make_json_serializable(self, obj: Any) -> Any:
        """Convert objects to JSON-serializable format."""
        if isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        
        if isinstance(obj, dict):
            return {k: self._make_json_serializable(v) for k, v in obj.items()}
        
        if isinstance(obj, (list, tuple)):
            return [self._make_json_serializable(item) for item in obj]
        
        if hasattr(obj, '__dict__'):
            return self._make_json_serializable(obj.__dict__)
        
        return str(obj)
    
    async def cmd_scan(self) -> int:
        """Scan command - universal server scanning."""
        print(f"\n{'='*80}")
        print(f"🔍 MCP Extractor v{__version__} - Universal Scanner")
        print(f"{'='*80}\n")
        
        # Build server configuration
        server_config = self._build_server_config()
        
        if not server_config:
            self.log("No server configuration provided", "error")
            self.log("\nUsage examples:", "info")
            self.log("  NPM package:   --package @sentry/mcp-server --token xxx", "info")
            self.log("  With token arg: --package @sentry/mcp-server --token xxx --token-arg='--access-token'", "info")
            self.log("  Custom command: --command 'python server.py' --name my-server", "info")
            return 1
        
        # Scan the server
        results = await self.scan_server(server_config)
        
        # Output results
        if self.args.json:
            self._output_json({server_config["name"]: results})
        else:
            self._output_text({server_config["name"]: results})
        
        # Export if requested
        if self.args.output:
            self._export_results({server_config["name"]: results}, self.args.output)
        
        # Cleanup if requested
        if self.args.cleanup:
            self.log("\nCleaning up NPX cache...", "info")
            NPXCleaner.clean_cache()
        
        return 0
    
    def _build_server_config(self) -> Optional[Dict[str, Any]]:
        """Build server configuration from CLI arguments."""
        
        # Option 1: NPM package
        if self.args.package:
            package = self.args.package
            name = self.args.name or package.split('/')[-1]
            
            # Build command
            args_list = [package]
            
            # Add custom server arguments first
            if self.args.server_args:
                args_list.extend(self.args.server_args)
            
            # Build environment
            env = {}
            if self.args.token:
                env["AUTH_TOKEN"] = self.args.token
                
                # Add token to args if token-arg specified
                if self.args.token_arg:
                    # Handle both formats: --token-arg=value or --token-arg value
                    token_arg_key = self.args.token_arg
                    # If it doesn't start with -, add --
                    if not token_arg_key.startswith('-'):
                        token_arg_key = f"--{token_arg_key}"
                    args_list.append(f"{token_arg_key}={self.args.token}")
                else:
                    # Default: try common token arg formats
                    # Most MCP servers accept --access-token
                    args_list.append(f"--access-token={self.args.token}")
            
            return {
                "name": name,
                "type": "stdio",
                "command": "npx",
                "args": args_list,
                "env": env
            }
        
        # Option 2: Custom command
        if self.args.command:
            name = self.args.name or "custom-server"
            
            # Parse command
            parts = self.args.command.split()
            command = parts[0]
            args_list = parts[1:] if len(parts) > 1 else []
            
            # Add custom server arguments
            if self.args.server_args:
                args_list.extend(self.args.server_args)
            
            # Add token
            env = {}
            if self.args.token:
                env["AUTH_TOKEN"] = self.args.token
                if self.args.token_arg:
                    token_arg_key = self.args.token_arg
                    if not token_arg_key.startswith('-'):
                        token_arg_key = f"--{token_arg_key}"
                    args_list.append(f"{token_arg_key}={self.args.token}")
            
            return {
                "name": name,
                "type": "stdio",
                "command": command,
                "args": args_list,
                "env": env
            }
        
        # Option 3: Remote URL
        if self.args.url:
            name = self.args.name or "remote-server"
            
            return {
                "name": name,
                "type": "remote",
                "url": self.args.url,
                "token": self.args.token
            }
        
        return None
    
    async def cmd_inspect(self) -> int:
        """Inspect package metadata without installing."""
        print(f"\n{'='*80}")
        print(f"🔍 MCP Package Inspector")
        print(f"{'='*80}\n")
        
        if not self.args.package:
            self.log("No package specified. Use --package", "error")
            return 1
        
        self.log(f"Fetching metadata for: {self.args.package}", "info")
        
        metadata = await NPMPackageMetadata.fetch_package_info(self.args.package)
        
        if not metadata:
            self.log("Failed to fetch package metadata", "error")
            return 1
        
        print(f"\n📦 Package: {metadata['name']}")
        print(f"   Version: {metadata['version']}")
        print(f"   Description: {metadata['description']}")
        
        if metadata.get('repository'):
            repo = metadata['repository']
            if isinstance(repo, dict):
                print(f"   Repository: {repo.get('url', 'N/A')}")
            else:
                print(f"   Repository: {repo}")
        
        # Try to extract tools from README
        if metadata.get('readme'):
            tools = NPMPackageMetadata.extract_tools_from_readme(metadata['readme'])
            
            if tools:
                print(f"\n🔧 Possible Tools (from README):")
                for tool in tools:
                    print(f"   • {tool['name']}: {tool['description']}")
            else:
                print(f"\n⚠️  Could not extract tool list from README")
                print(f"   Run with scan to connect and discover tools")
        
        print()
        return 0
    
    async def cmd_cleanup(self) -> int:
        """Clean NPX cache."""
        print(f"\n{'='*80}")
        print(f"🧹 NPX Cache Cleanup")
        print(f"{'='*80}\n")
        
        cache_size = NPXCleaner.get_cache_size()
        print(f"Current cache size: {cache_size}\n")
        
        if self.args.force:
            NPXCleaner.clean_cache()
        else:
            response = input("Clean entire NPX cache? (y/N): ")
            if response.lower() == 'y':
                NPXCleaner.clean_cache()
            else:
                print("Cancelled")
        
        return 0
    
    def _output_text(self, results: Dict[str, Any]) -> None:
        """Output results in text format."""
        print(f"\n{'='*80}")
        print("📊 Scan Results")
        print(f"{'='*80}\n")
        
        for server_name, data in results.items():
            status = "✅" if data["connection_success"] else "❌"
            print(f"{status} {server_name}")
            
            if data["connection_success"]:
                print(f"   Tools: {len(data['tools'])}")
                print(f"   Resources: {len(data['resources'])}")
                print(f"   Prompts: {len(data['prompts'])}")
                print(f"   Scan time: {data['scan_time']:.2f}s")
                
                if self.args.list_tools and data['tools']:
                    print(f"\n   🔧 Tools:")
                    for tool in data['tools']:
                        desc = tool.description[:60] + "..." if len(tool.description) > 60 else tool.description
                        print(f"      • {tool.name}: {desc}")
                        if self.verbose and tool.parameters:
                            print(f"        Parameters: {list(tool.parameters.keys())}")
                
                if self.args.list_resources and data['resources']:
                    print(f"\n   📄 Resources:")
                    for resource in data['resources']:
                        print(f"      • {resource.uri}: {resource.name}")
                
                if self.args.list_prompts and data['prompts']:
                    print(f"\n   💭 Prompts:")
                    for prompt in data['prompts']:
                        print(f"      • {prompt.name}: {prompt.description}")
            else:
                print(f"   Error: {data['error']}")
            
            print()
    
    def _output_json(self, results: Dict[str, Any]) -> None:
        """Output results in JSON format."""
        output = {}
        
        for server_name, data in results.items():
            output[server_name] = {
                "connection_success": data["connection_success"],
                "scan_time": data["scan_time"],
                "tools": [
                    self._make_json_serializable(asdict(t)) 
                    for t in data["tools"]
                ],
                "resources": [
                    self._make_json_serializable(asdict(r)) 
                    for r in data["resources"]
                ],
                "prompts": [
                    self._make_json_serializable(asdict(p)) 
                    for p in data["prompts"]
                ],
                "error": data["error"]
            }
        
        print(json.dumps(output, indent=2))
    
    def _export_results(self, results: Dict[str, Any], output_path: str) -> None:
        """Export results to file."""
        output = {}
        
        for server_name, data in results.items():
            output[server_name] = {
                "connection_success": data["connection_success"],
                "scan_time": data["scan_time"],
                "tools": [
                    self._make_json_serializable(asdict(t)) 
                    for t in data["tools"]
                ],
                "resources": [
                    self._make_json_serializable(asdict(r)) 
                    for r in data["resources"]
                ],
                "prompts": [
                    self._make_json_serializable(asdict(p)) 
                    for p in data["prompts"]
                ],
                "error": data["error"]
            }
        
        try:
            with open(output_path, 'w') as f:
                json.dump(output, f, indent=2)
            
            self.log(f"Results exported to {output_path}", "success")
        except Exception as e:
            self.log(f"Export failed: {e}", "error")
    
    async def run(self) -> int:
        """Run the CLI command."""
        if self.args.command_name == "scan":
            return await self.cmd_scan()
        elif self.args.command_name == "inspect":
            return await self.cmd_inspect()
        elif self.args.command_name == "cleanup":
            return await self.cmd_cleanup()
        else:
            self.log(f"Unknown command: {self.args.command_name}", "error")
            return 1


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="mcp-extractor",
        description="Universal MCP server scanner - scan ANY MCP server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic scan (auto-detects token format)
  mcp-extractor scan --package @sentry/mcp-server --token sntrys_xxx

  # With custom token argument (use = syntax)
  mcp-extractor scan --package @sentry/mcp-server --token xxx --token-arg='--access-token'
  
  # Or without dashes in token-arg
  mcp-extractor scan --package @notion/mcp-server --token xxx --token-arg=api-key

  # List tools
  mcp-extractor scan --package @sentry/mcp-server --token xxx --list-tools

  # Custom server arguments
  mcp-extractor scan --package @sentry/mcp-server --token xxx --server-args --host sentry.io

  # Custom command
  mcp-extractor scan --command "python local_server.py" --name calculator

  # Inspect package without installing
  mcp-extractor inspect --package @sentry/mcp-server

  # Clean NPX cache
  mcp-extractor cleanup --force

  # Scan and cleanup
  mcp-extractor scan --package @sentry/mcp-server --token xxx --cleanup --list-tools
        """
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}"
    )
    
    subparsers = parser.add_subparsers(dest="command_name", help="Command to run")
    
    # Scan command
    scan_parser = subparsers.add_parser(
        "scan",
        help="Scan an MCP server"
    )
    
    # Server specification
    server_group = scan_parser.add_argument_group("server specification (choose one)")
    server_group.add_argument(
        "--package", "-p",
        help="NPM package name (e.g., @sentry/mcp-server)"
    )
    server_group.add_argument(
        "--command", "-c",
        help="Custom command to run server (e.g., 'python server.py')"
    )
    server_group.add_argument(
        "--url", "-u",
        help="Remote server URL (e.g., https://mcp.example.com)"
    )
    
    # Server options
    opts_group = scan_parser.add_argument_group("server options")
    opts_group.add_argument(
        "--name", "-n",
        help="Custom name for the server"
    )
    opts_group.add_argument(
        "--token", "-t",
        help="Authentication token"
    )
    opts_group.add_argument(
        "--token-arg",
        metavar="ARG",
        help="Token argument name (e.g., 'access-token' or 'api-key'). Use with = like --token-arg=access-token"
    )
    opts_group.add_argument(
        "--server-args",
        nargs="+",
        metavar="ARG",
        help="Additional arguments to pass to server"
    )
    
    # Output options
    output_group = scan_parser.add_argument_group("output options")
    output_group.add_argument(
        "--json",
        action="store_true",
        help="Output in JSON format"
    )
    output_group.add_argument(
        "--output", "-o",
        help="Export results to file"
    )
    output_group.add_argument(
        "--list-tools",
        action="store_true",
        help="List discovered tools"
    )
    output_group.add_argument(
        "--list-resources",
        action="store_true",
        help="List discovered resources"
    )
    output_group.add_argument(
        "--list-prompts",
        action="store_true",
        help="List discovered prompts"
    )
    
    # Connection options
    conn_group = scan_parser.add_argument_group("connection options")
    conn_group.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="Connection timeout in seconds (default: 10)"
    )
    conn_group.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output"
    )
    conn_group.add_argument(
        "--cleanup",
        action="store_true",
        help="Clean NPX cache after scan"
    )
    
    # Inspect command
    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Inspect package metadata without installing"
    )
    inspect_parser.add_argument(
        "--package", "-p",
        required=True,
        help="NPM package name"
    )
    inspect_parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output"
    )
    inspect_parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="Timeout"
    )
    
    # Cleanup command
    cleanup_parser = subparsers.add_parser(
        "cleanup",
        help="Clean NPX cache"
    )
    cleanup_parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Skip confirmation"
    )
    cleanup_parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output"
    )
    cleanup_parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="Timeout"
    )
    
    # Parse args
    args = parser.parse_args()
    
    # Default to scan
    if not args.command_name:
        parser.print_help()
        sys.exit(1)
    
    # Run CLI
    cli = MCPExtractorCLI(args)
    
    try:
        exit_code = asyncio.run(cli.run())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

