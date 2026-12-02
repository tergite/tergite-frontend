# This code is part of Tergite
#
# (C) Copyright Simon Genne, Arvid Holmqvist, Bashar Oumari, Jakob Ristner,
#               Björn Rosengren, and Jakob Wik 2022 (BSc project)
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.
#
# Refactored by Martin Ahindura 2023-11-08
"""Utilities specific to models"""

import sys
from datetime import datetime
from typing import Any, Optional, Sequence, TypeVar, get_args

from pydantic import BaseModel, ConfigDict, Field, create_model

from utils.date_time import get_utc_now

Model = TypeVar("Model", bound=BaseModel)


class PartialMeta(BaseModel):
    """The base model for partial models that have all fields as optional"""

    model_config = ConfigDict(extra="ignore")


class ChangeTracked(BaseModel):
    """A record that knows when MSS last wrote it, in an order every database sorts the
    same, so that the export can read the records changed since its last run"""

    changed_at: datetime = Field(default_factory=get_utc_now)


def create_partial_model(
    name: str, original: type[Model], exclude: Sequence[str] = (), default: Any = None
) -> type[Model]:
    """Creates a model that has all its fields as optional based on the original

    Args:
        name: the name of the new model
        original: the original model whose fields are to be passed in as query params
        exclude: the fields of the original to exclude
        default: the default value of the fields

    Returns:
        the model to be used in the router
    """
    # make all fields optional so that the query parameters are optional
    fields = {
        name: (_as_optional(field.annotation), default)
        for name, field in original.model_fields.items()
        if name not in exclude
    }

    return create_model(
        name,
        # module of the calling function
        __module__=sys._getframe(1).f_globals["__name__"],
        __doc__=f"{PartialMeta.__doc__}\n\nOriginal:\n{original.__doc__}",
        __base__=(PartialMeta,),
        **fields,
    )


def _as_optional(type__) -> type:
    """Converts the type into an optional type if it was not one already

    Args:
        type__: the type to convert

    Returns:
        The type as an optional type
    """
    if type(None) in get_args(type__):
        return type__
    return Optional[type__]
