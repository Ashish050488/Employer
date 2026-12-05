"""HTTP service that exposes the Harbor task factory pipeline to many users.

Start it with ``python -m harbor_pipeline.service``; see README.md in this folder. The application
factory lives in ``harbor_pipeline.service.application`` (kept out of this module so the fake
pipeline subprocess does not import the web stack).
"""
