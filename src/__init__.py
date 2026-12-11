"""Space GPU Reality Check: the project's Python package (see README.md)."""

import warnings

# The Python that ships with macOS is built with LibreSSL, and urllib3 prints a notice
# about that when it is imported. The notice does not affect any request made here,
# so it is silenced once for the whole project.
warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")
