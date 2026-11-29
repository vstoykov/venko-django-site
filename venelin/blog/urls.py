from django.urls import path

from .feeds import latest_entries_feed
from .views import blog_entry, blog_entry_json, blog_index, blog_index_json

app_name = 'blog'
urlpatterns = [
    path('feed/', latest_entries_feed, name="feed"),
    path('index.json', blog_index_json, name='index.json'),
    path('<category>.json', blog_index_json, name='category.json'),
    path('<category>/', blog_index, name='category'),
    path('<category>/<entry>.json', blog_entry_json, name='entry.json'),
    path('<category>/<entry>/', blog_entry, name='entry'),
    path('', blog_index, name='index'),
]
