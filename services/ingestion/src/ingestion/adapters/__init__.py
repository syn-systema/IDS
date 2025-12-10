"""Ingestion adapters for various data sources."""

from ingestion.adapters.base import BaseAdapter
from ingestion.adapters.file import FileAdapter
from ingestion.adapters.api import APIAdapter

__all__ = ["BaseAdapter", "FileAdapter", "APIAdapter"]
