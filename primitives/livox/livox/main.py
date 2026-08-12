#!/usr/bin/env python3
"""livox — Robonix primitive provider."""
from robonix_api import Primitive, Ok

# `id` must equal this entry's `name:` in the deploy robonix_manifest.yaml.
# `namespace` groups the capabilities this provider declares.
provider = Primitive(id="livox", namespace="robonix/primitive/livox")


@provider.on_init
def init(cfg: dict):
    # TODO: initialise hardware / resources; declare capabilities to atlas.
    return Ok()


if __name__ == "__main__":
    provider.run()
