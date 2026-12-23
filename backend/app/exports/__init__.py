"""Microsoft 365 analysis files (xlsx, docx, pdf) built from the same data as the app.

`model` assembles one source-agnostic analysis from either the public research dataset or the
visitor's demo records (never both); `workbook` and `report` only render it. Files are built
in memory per request and never stored.
"""
