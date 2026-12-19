"""First Look Sites: lead finder and preview site builder (version 1).

Step 1 of the Solo Business Agent loop. It finds local food spots with no
website or a weak one, scores them by fit, and builds a free preview site for
a chosen lead. It spends nothing and contacts no one: there is no email, SMS,
call or publishing code in this package. Previews are written to local files.

Evidence state: BUILT NOT YET LIVE-VERIFIED. Unit tests pass with fixtures;
the OpenStreetMap source and the website checker have not run against the
live internet from the build environment.
"""

__all__ = ["models", "sources", "site_check", "scoring", "preview", "cli"]
