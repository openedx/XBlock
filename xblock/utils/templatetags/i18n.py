"""
XBlock-aware ``trans`` and ``blocktrans`` (and ``translate`` and ``blocktranslate``) template tags.

With an XBlock i18n service in the template context as ``_i18n_service``, strings in the service's
catalog are translated by it; everything else uses Django's translation. If a template also loads
Django's ``i18n``, load this library last: ``{% load i18n xblock_i18n %}``.

``ResourceLoader.render_django_template`` loads it as ``i18n`` or ``xblock_i18n``. Django's own
engine loads it as ``xblock_i18n`` when ``xblock.django`` is installed.

Originally based on https://github.com/eduNEXT/django-xblock-i18n.
"""

import gettext
from contextlib import contextmanager

from django.conf import settings
from django.template import Library, Node
from django.templatetags import i18n
from django.utils.translation import trans_real
from django.utils.translation.trans_real import CONTEXT_SEPARATOR

I18N_SERVICE_CONTEXT_KEY = "_i18n_service"

register = Library()

_UNSET = object()


class BlockFirstTranslation:
    """
    A translation object that tries an XBlock i18n service first, then another translation object.

    It implements the parts of the ``gettext.NullTranslations`` interface that Django's translation
    functions call on the active translation object.
    """

    def __init__(self, i18n_service, fallback):
        self._service = i18n_service
        self._fallback = fallback
        self._catalogs = self._service_catalogs(i18n_service)

    @staticmethod
    def _service_catalogs(i18n_service):
        """
        Return the catalogs the service translates from: its own, then each base-language fallback
        (``fr_CA`` -> ``fr``). Only ``gettext`` translation objects are followed, so a ``Mock``
        service cannot make the walk run forever.
        """
        catalogs, seen = [], set()
        translator = i18n_service
        while id(translator) not in seen:
            seen.add(id(translator))
            catalog = getattr(translator, "_catalog", None)
            if catalog:
                catalogs.append(catalog)
            translator = getattr(translator, "_fallback", None)
            if not isinstance(translator, gettext.NullTranslations):
                break
        return catalogs

    def _service_has(self, *keys):
        return any(key in catalog for catalog in self._catalogs for key in keys)

    def gettext(self, message):
        if self._service_has(message):
            return self._service.gettext(message)
        return self._fallback.gettext(message)

    def ngettext(self, msgid1, msgid2, n):
        if self._service_has((msgid1, 0), (msgid1, 1)):
            return self._service.ngettext(msgid1, msgid2, n)
        return self._fallback.ngettext(msgid1, msgid2, n)

    def pgettext(self, context, message):
        if self._service_has(f"{context}{CONTEXT_SEPARATOR}{message}"):
            return self._service.pgettext(context, message)
        return self._fallback.pgettext(context, message)

    def npgettext(self, context, msgid1, msgid2, n):
        key = f"{context}{CONTEXT_SEPARATOR}{msgid1}"
        if self._service_has((key, 0), (key, 1)):
            return self._service.npgettext(context, msgid1, msgid2, n)
        return self._fallback.npgettext(context, msgid1, msgid2, n)

    def to_language(self):
        return self._fallback.to_language()

    def language(self):
        return self._fallback.language()


@contextmanager
def block_translation(i18n_service):
    """
    Make ``i18n_service`` the first place Django's translation functions look, in this thread only,
    and restore the previous active translation afterwards. Nothing shared is modified.
    """
    previous = getattr(trans_real._active, "value", _UNSET)  # pylint: disable=protected-access
    fallback = previous if previous is not _UNSET else trans_real.translation(settings.LANGUAGE_CODE)
    trans_real._active.value = BlockFirstTranslation(i18n_service, fallback)  # pylint: disable=protected-access
    try:
        yield
    finally:
        if previous is _UNSET:
            del trans_real._active.value  # pylint: disable=protected-access
        else:
            trans_real._active.value = previous  # pylint: disable=protected-access


class ProxyTransNode(Node):
    """
    This node is a proxy of a django TranslateNode.
    """
    def __init__(self, do_translate_node):
        """
        Initialize the ProxyTransNode
        """
        self.do_translate = do_translate_node

    def render(self, context):
        """
        Renders the translated text using the XBlock i18n service, if available.
        """
        i18n_service = context.get(I18N_SERVICE_CONTEXT_KEY, None)
        if not i18n_service:
            return self.do_translate.render(context)
        with block_translation(i18n_service):
            return self.do_translate.render(context)


@register.tag('translate')
@register.tag('trans')
def xblock_translate(parser, token):
    """
    Proxy implementation of the i18n `trans` / `translate` tag.
    """
    return ProxyTransNode(i18n.do_translate(parser, token))


@register.tag('blocktranslate')
@register.tag('blocktrans')
def xblock_translate_block(parser, token):
    """
    Proxy implementation of the i18n `blocktrans` / `blocktranslate` tag.
    """
    return ProxyTransNode(i18n.do_block_translate(parser, token))
