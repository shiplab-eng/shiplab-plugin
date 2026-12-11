# Shiplab Plugin

Access and analyze Shiplab shipping invoices and charges from Claude or Codex.

Both integrations share one Agent Skill (`skills/shiplab`) and the same remote MCP server (`https://mcp.shiplab.com/mcp`).

## What it does

- Export shipping invoices and charges as CSV
- Filter by carrier, date range, company
- Get analytical insights on shipping costs
- Works with UPS, FedEx, DHL, and any carrier connected to Shiplab

## Authentication

Hosted Claude and ChatGPT/Codex Connect flows use Shiplab OAuth. Sign in when the client prompts you.

For local MCP clients that do not run OAuth (for example some Cursor setups), send your Shiplab API token as `Authorization: Bearer <token>` to the MCP endpoint. See [Shiplab MCP docs](https://api.shiplab.com/llms.txt).

## Install for Claude

Claude Code or Claude Cowork:

```bash
claude plugin install https://github.com/shiplab-eng/shiplab-plugin
```

## Install for Codex

Register this repository as a Codex plugin marketplace, then install `shiplab` from that source:

```bash
codex plugin marketplace add shiplab-eng/shiplab-plugin
```

In the ChatGPT desktop app, open the Plugins Directory, select the Shiplab marketplace, and install the plugin. Complete OAuth when prompted.

The Codex marketplace catalog lives at `.agents/plugins/marketplace.json`. Packaging details are in the [OpenAI plugin docs](https://developers.openai.com/plugins/build/plugins).

Authenticated end-to-end install was not verified in Claude Code or Codex in every environment; the manifests follow the current Claude and Codex packaging docs, and the MCP host advertises OAuth discovery.

## Example prompts

```
Download last month's invoices
How much did UPS shipping cost in the first quarter of the year?
Compare FedEx and DHL costs for the current year
List my active connections
```

## Available data

**Invoices:** invoice totals, amounts, package counts, due dates, exceptions

**Charges:** per-shipment charges, tracking numbers, service types, charge descriptions, origin/destination addresses

## Validate locally

```bash
python3 scripts/validate.py
```

Checks JSON manifests, Agent Skills frontmatter, referenced paths, and the shared MCP auth block.

## Requirements

- Claude Code / Claude Cowork, or Codex / ChatGPT with plugin support
- Shiplab account with access to the organization MCP tools
