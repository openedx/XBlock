"""
Tests for the ``xblock_i18n`` template tag library.
"""
import gettext
from unittest import TestCase
from unittest.mock import Mock

from django.apps import apps
from django.template import Context, Template
from django.template.backends.django import DjangoTemplates
from django.utils import translation
from django.utils.translation import trans_real

from django.utils.translation.trans_real import CONTEXT_SEPARATOR

from xblock.test.utils.test_resources import MockI18nService
from xblock.utils.templatetags.i18n import I18N_SERVICE_CONTEXT_KEY, BlockFirstTranslation


class FakePluralI18nService:
    """
    An i18n service with one plural string, in the shape ``BlockFirstTranslation`` reads.
    """
    _catalog = {
        ("%(n)s apple", 0): "%(n)s manzana",
        ("%(n)s apple", 1): "%(n)s manzanas",
    }

    def gettext(self, message):
        return self._catalog.get(message, message)

    def ngettext(self, singular, plural, n):
        return self._catalog.get((singular, int(n != 1)), singular if n == 1 else plural)


class CatalogTranslations(gettext.NullTranslations):
    """
    A ``GNUTranslations``-like object built from a dict, chained to a fallback like ``gettext`` does.
    """
    def __init__(self, catalog, fallback=None):
        super().__init__()
        self._catalog = catalog
        if fallback:
            self.add_fallback(fallback)

    def gettext(self, message):
        if message in self._catalog:
            return self._catalog[message]
        return super().gettext(message)


class RegionalI18nService:
    """
    A service shaped like openedx-platform's ``XBlockI18nService``: it forwards to a ``fr_CA``
    translator that falls back to ``fr``.
    """
    def __init__(self):
        self.translator = CatalogTranslations(
            {"Only in fr_CA": "fr_CA-ok"},
            fallback=CatalogTranslations({"Only in fr": "fr-ok"}),
        )

    def __getattr__(self, name):
        return getattr(self.translator, name)


def render(source, **context):
    """Render ``source`` with Django's own engine, so ``{% load %}`` goes through installed apps."""
    return Template(source).render(Context(context)).strip()


class XBlockI18nTagLibraryTest(TestCase):
    """
    ``{% load xblock_i18n %}`` works in Django's engine and translates through the block's service.
    """
    TRANS_TEMPLATE = '{% load xblock_i18n %}{% trans "Translate 1" %}'

    def test_app_is_installed(self):
        assert apps.get_app_config("xblock_django_integration").name == "xblock.django"

    def test_trans_uses_the_service(self):
        assert render(self.TRANS_TEMPLATE, **{I18N_SERVICE_CONTEXT_KEY: MockI18nService()}) == "tRaNsLaTe !"

    def test_trans_without_service_uses_django(self):
        assert render(self.TRANS_TEMPLATE) == "Translate 1"

    def test_strings_missing_from_the_service_fall_back_to_django(self):
        # "Yes" is in Django's own catalogs; "Translate 2" is in neither.
        source = '{% load xblock_i18n %}{% trans "Yes" %} {% trans "Translate 2" %}'
        with translation.override("de"):
            assert render(source, **{I18N_SERVICE_CONTEXT_KEY: MockI18nService()}) == "Ja Translate 2"

    def test_blocktrans_plural_uses_the_service(self):
        source = (
            "{% load xblock_i18n %}"
            "{% blocktrans count n=count %}{{ n }} apple{% plural %}{{ n }} apples{% endblocktrans %}"
        )
        service = FakePluralI18nService()
        assert render(source, count=1, **{I18N_SERVICE_CONTEXT_KEY: service}) == "1 manzana"
        assert render(source, count=3, **{I18N_SERVICE_CONTEXT_KEY: service}) == "3 manzanas"

    def test_strings_in_the_service_fallback_catalog_use_the_service(self):
        """A regional catalog's base-language fallback (fr_CA -> fr) counts as the block's catalog."""
        source = '{% load xblock_i18n %}{% trans "Only in fr_CA" %} {% trans "Only in fr" %}'
        assert render(source, **{I18N_SERVICE_CONTEXT_KEY: RegionalI18nService()}) == "fr_CA-ok fr-ok"

    def test_translate_uses_the_service(self):
        source = '{% load xblock_i18n %}{% translate "Translate 1" %}'
        assert render(source, **{I18N_SERVICE_CONTEXT_KEY: MockI18nService()}) == "tRaNsLaTe !"

    def test_blocktranslate_plural_uses_the_service(self):
        source = (
            "{% load xblock_i18n %}"
            "{% blocktranslate count n=count %}{{ n }} apple{% plural %}{{ n }} apples{% endblocktranslate %}"
        )
        assert render(source, count=3, **{I18N_SERVICE_CONTEXT_KEY: FakePluralI18nService()}) == "3 manzanas"

    def test_loaded_after_django_i18n_overrides_its_tags(self):
        source = '{% load i18n xblock_i18n %}{% trans "Translate 1" %} {% translate "Translate 1" %}'
        assert render(source, **{I18N_SERVICE_CONTEXT_KEY: MockI18nService()}) == "tRaNsLaTe ! tRaNsLaTe !"

    def test_included_templates_use_the_service(self):
        """
        ``{% include %}`` is why blocks render through Django's engine. The cached loader also reuses
        compiled nodes across renders, so check a second render with and without the service.
        """
        backend = DjangoTemplates({"NAME": "test", "DIRS": [], "APP_DIRS": False, "OPTIONS": {"loaders": [
            ("django.template.loaders.cached.Loader", [
                ("django.template.loaders.locmem.Loader", {
                    "block.html": '{% load xblock_i18n %}[{% include "part.html" %}]',
                    "part.html": '{% load xblock_i18n %}{% trans "Translate 1" %}',
                }),
            ]),
        ]}})
        template = backend.get_template("block.html")
        for _ in range(2):
            assert template.render({I18N_SERVICE_CONTEXT_KEY: MockI18nService()}).strip() == "[tRaNsLaTe !]"
            assert template.render({}).strip() == "[Translate 1]"

    def test_context_strings_use_the_service(self):
        source = (
            "{% load xblock_i18n %}"
            '{% trans "May" context "month" %} '
            '{% blocktrans context "fruit" count n=count %}{{ n }} pear{% plural %}{{ n }} pears{% endblocktrans %}'
        )
        assert render(source, count=2, **{I18N_SERVICE_CONTEXT_KEY: DictI18nService()}) == "block:May block:pears"

    def test_restores_the_active_translation_after_an_exception(self):
        class FailingI18nService:
            _catalog = {"Translate 1": "unused"}

            def gettext(self, message):
                raise RuntimeError(message)

        with translation.override("en"):
            active_before = trans_real._active.value  # pylint: disable=protected-access
            with self.assertRaises(RuntimeError):
                render(self.TRANS_TEMPLATE, **{I18N_SERVICE_CONTEXT_KEY: FailingI18nService()})
            assert trans_real._active.value is active_before  # pylint: disable=protected-access

    def test_nothing_leaks_into_the_active_translation(self):
        """
        Rendering the same compiled template repeatedly with a service must not change what Django
        translates afterwards, with or without the service, in this thread.
        """
        template = Template(self.TRANS_TEMPLATE)
        with translation.override("en"):
            active_before = trans_real._active.value  # pylint: disable=protected-access
            for _ in range(3):
                assert template.render(Context({I18N_SERVICE_CONTEXT_KEY: MockI18nService()})).strip() == "tRaNsLaTe !"
                assert template.render(Context({})).strip() == "Translate 1"
                assert translation.gettext("Translate 1") == "Translate 1"
            assert trans_real._active.value is active_before  # pylint: disable=protected-access

    def test_restores_an_unset_active_translation(self):
        """With no active translation, rendering falls back to LANGUAGE_CODE and leaves it unset."""
        translation.deactivate()
        assert not hasattr(trans_real._active, "value")  # pylint: disable=protected-access
        assert render(self.TRANS_TEMPLATE, **{I18N_SERVICE_CONTEXT_KEY: MockI18nService()}) == "tRaNsLaTe !"
        assert not hasattr(trans_real._active, "value")  # pylint: disable=protected-access


class DictI18nService:
    """
    A service that translates from a ``GNUTranslations``-style catalog, plain and with context.
    """
    _catalog = {
        "Yes": "block:Yes",
        ("%(n)s apple", 0): "block:apple",
        ("%(n)s apple", 1): "block:apples",
        f"month{CONTEXT_SEPARATOR}May": "block:May",
        (f"fruit{CONTEXT_SEPARATOR}%(n)s pear", 0): "block:pear",
        (f"fruit{CONTEXT_SEPARATOR}%(n)s pear", 1): "block:pears",
    }

    def gettext(self, message):
        return self._catalog[message]

    def ngettext(self, singular, _plural, n):
        return self._catalog[(singular, int(n != 1))]

    def pgettext(self, context, message):
        return self._catalog[f"{context}{CONTEXT_SEPARATOR}{message}"]

    def npgettext(self, context, singular, _plural, n):
        return self._catalog[(f"{context}{CONTEXT_SEPARATOR}{singular}", int(n != 1))]


class FallbackTranslation:
    """Stands in for Django's active translation object."""

    def gettext(self, message):
        return f"django:{message}"

    def ngettext(self, singular, plural, n):
        return f"django:{singular if n == 1 else plural}"

    def pgettext(self, context, message):
        return f"django:{context}:{message}"

    def npgettext(self, context, singular, plural, n):
        return f"django:{context}:{singular if n == 1 else plural}"

    def to_language(self):
        return "de"

    def language(self):
        return "de"


class BlockFirstTranslationTest(TestCase):
    """
    ``BlockFirstTranslation`` uses the service for strings in its catalog and the fallback for the rest.
    """

    def setUp(self):
        super().setUp()
        self.translation = BlockFirstTranslation(DictI18nService(), FallbackTranslation())

    def test_gettext(self):
        assert self.translation.gettext("Yes") == "block:Yes"
        assert self.translation.gettext("No") == "django:No"

    def test_ngettext(self):
        assert self.translation.ngettext("%(n)s apple", "%(n)s apples", 3) == "block:apples"
        assert self.translation.ngettext("%(n)s plum", "%(n)s plums", 3) == "django:%(n)s plums"

    def test_pgettext(self):
        assert self.translation.pgettext("month", "May") == "block:May"
        assert self.translation.pgettext("verb", "May") == "django:verb:May"

    def test_npgettext(self):
        assert self.translation.npgettext("fruit", "%(n)s pear", "%(n)s pears", 1) == "block:pear"
        assert self.translation.npgettext("tree", "%(n)s pear", "%(n)s pears", 2) == "django:tree:%(n)s pears"

    def test_language_comes_from_the_fallback(self):
        assert self.translation.to_language() == "de"
        assert self.translation.language() == "de"

    def test_a_fallback_cycle_is_read_once(self):
        service = CatalogTranslations({"Yes": "block:Yes"})
        service._fallback = service  # pylint: disable=protected-access
        block_first = BlockFirstTranslation(service, FallbackTranslation())
        assert block_first.gettext("Yes") == "block:Yes"
        assert block_first.gettext("No") == "django:No"

    def test_a_link_without_a_catalog_is_skipped(self):
        service = CatalogTranslations({}, fallback=CatalogTranslations({"Yes": "block:Yes"}))
        block_first = BlockFirstTranslation(service, FallbackTranslation())
        assert block_first.gettext("Yes") == "block:Yes"
        assert block_first.gettext("No") == "django:No"

    def test_a_mock_service_is_not_walked(self):
        """
        A ``Mock`` returns a new ``Mock`` for every attribute, so following its ``_fallback`` would
        never end. Downstream test suites use ``Mock(_catalog={})`` as the i18n service.
        """
        block_first = BlockFirstTranslation(Mock(_catalog={}), FallbackTranslation())
        assert block_first.gettext("Yes") == "django:Yes"
        source = '{% load xblock_i18n %}{% trans "Translate 1" %}'
        assert render(source, **{I18N_SERVICE_CONTEXT_KEY: Mock(_catalog={})}) == "Translate 1"
