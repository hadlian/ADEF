"""ADEF's MCP server: an interface to the common extraction command, not an extraction engine.

server.py is the only module that needs the MCP SDK (requirements.txt here). The others use the standard library only,
and nothing in adef/ imports this package.
"""
VERSION = "0.1.0"
