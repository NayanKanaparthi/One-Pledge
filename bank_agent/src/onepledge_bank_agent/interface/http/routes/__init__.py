"""One router per tag of `bank_agent.yaml`.

These modules do not use postponed annotations: FastAPI reads a route's parameter annotations at
decoration time, and a route's dependency is built from the services its router closes over, which a
postponed annotation could not resolve.
"""
