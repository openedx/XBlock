"""
Django app configuration for XBlock.
"""

from django.apps import AppConfig


class XBlockDjangoConfig(AppConfig):
    """
    Add ``"xblock.django"`` to ``INSTALLED_APPS`` so Django's own template engine can
    ``{% load xblock_i18n %}``: translation tags that use the block's i18n service from the template
    context. Templates rendered by ``ResourceLoader`` don't need it.
    """

    name = "xblock.django"
    label = "xblock_django_integration"
    verbose_name = "XBlock Django integration"
