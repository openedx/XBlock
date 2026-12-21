"""
``{% load xblock_i18n %}``: the tags of ``xblock.utils.templatetags.i18n``, under a name Django's
engine can load. Pass the block's i18n service in the template context as ``_i18n_service``.
"""

from xblock.utils.templatetags.i18n import register  # pylint: disable=unused-import
