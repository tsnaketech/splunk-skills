# @splunk/splunk-ui-mcp — Reference

**npm**: `@splunk/splunk-ui-mcp`  
**Current version**: 0.4.0  
**Category**: Design System (Featured + Toolkit)  
**Docs**: https://splunkui.splunk.com/Packages/splunk-ui-mcp/

## Description

MCP (Model Context Protocol) server for the Splunk UI Design System.  
Lets AI assistants (Claude, Cursor, Copilot…) access Splunk UI documentation
and components directly from their development environment.

> ⚠️ Not to be confused with the MCP Server for Splunk Platform (Splunkbase app 7931),
> which queries Splunk Enterprise/Cloud data.
> This package covers the **Design System documentation** only.

## Installation

```bash
npm install -g @splunk/splunk-ui-mcp
# or
npx @splunk/splunk-ui-mcp
```

## Configuration in Claude Desktop

```json
{
  "mcpServers": {
    "splunk-ui": {
      "command": "npx",
      "args": ["-y", "@splunk/splunk-ui-mcp"]
    }
  }
}
```

## Configuration in VS Code (Cline / Continue)

```json
{
  "mcpServers": {
    "splunk-ui": {
      "command": "npx",
      "args": ["@splunk/splunk-ui-mcp"]
    }
  }
}
```

## Exposed capabilities

The MCP server provides access to:
- Documentation for every `@splunk/react-ui` component
- Props, code examples, and best practices
- Documentation for the `@splunk/*` packages
- Design tokens (colors, typography, spacing)
- Recommended architecture patterns

## Relationship with docs-llm in @splunk/react-ui

The `@splunk/react-ui` v5.x package includes a `docs-llm/` directory with
LLM-optimized documentation. The `@splunk/splunk-ui-mcp` server uses this
content to answer questions about components.

```bash
# Browse the LLM documentation directly
ls node_modules/@splunk/react-ui/docs-llm/
```

## Usage — querying the documentation via MCP

Once configured, the AI can answer questions such as:
- "What are the props of the Table component?"
- "How do I use SplunkThemeProvider?"
- "Give me an example of a Modal with a footer"
- "Which layout components exist in @splunk/react-ui?"
