from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from venelin.api import json_view

from .models import Category, Entry


def _serialize_category(category):
    data = {
        'title': category.title,
        'slug': category.slug,
    }
    if hasattr(category, 'entries_count'):
        data['entries_count'] = category.entries_count
    return data


def _serialize_entry(entry):
    return {
        'title': entry.title,
        'slug': entry.slug,
        'category': _serialize_category(entry.category),
        'content': entry.content,
        'seo_keywords': entry.seo_keywords,
        'seo_description': entry.get_seo_description(),
        'created': entry.created,
        'modified': entry.modified,
        'identifier': entry.get_identifier(),
    }


def _get_blog_index_context(category=None):
    entries = Entry.objects.published()

    if category:
        category = get_object_or_404(Category, slug=category)
        entries = entries.filter(category=category)

    return {
        'category': category,
        'entries': entries,
        'categories': Category.objects.active(),
    }


def _get_blog_entry_context(request, category, entry):
    qs = Entry.objects.all() if request.user.is_superuser else Entry.objects.published()
    entry = get_object_or_404(qs, category__slug=category, slug=entry)
    return {
        'entry': entry,
        'category': entry.category,
        'categories': Category.objects.active(),
    }


def blog_index(request, category=None):
    context = _get_blog_index_context(category=category)
    return render(request, 'blog/index.html', context)


def blog_entry(request, category, entry):
    context = _get_blog_entry_context(request, category, entry)
    return render(request, 'blog/entry.html', context)


@json_view
@require_safe
def blog_index_json(request, category=None):
    context = _get_blog_index_context(category=category)
    return {
        'data': {
            'category': _serialize_category(context['category']) if context['category'] else None,
            'entries': [_serialize_entry(entry) for entry in context['entries']],
            'categories': [_serialize_category(cat) for cat in context['categories']],
        }
    }


@json_view
@require_safe
def blog_entry_json(request, category, entry):
    context = _get_blog_entry_context(request, category, entry)
    return {
        'data': {
            'entry': _serialize_entry(context['entry']),
            'category': _serialize_category(context['category']),
            'categories': [_serialize_category(cat) for cat in context['categories']],
        }
    }
