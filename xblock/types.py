"""
Type annotations/definitions used by the XBlock library.
"""

JsonType = None | int | str | bool | list["JsonType"] | dict[str, "JsonType"]
