from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from venelin.blog.models import Category, Entry


class BlogTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category1 = Category.objects.create(title='Linux', slug='linux')
        cls.category2 = Category.objects.create(title='Django', slug='django')
        cls.category3 = Category.objects.create(title='No public entries', slug='no-public-entries')
        cls.category4 = Category.objects.create(title='No entries', slug='no-entries')

        cls.category1entry1 = Entry.objects.create(
            title="Post About Linux",
            slug='post-about-linux',
            category=cls.category1,
            content="<p>Content about Linux</p>",
            is_published=True,
            created=timezone.now() - timedelta(days=10),
        )

        cls.category1entry2 = Entry.objects.create(
            title="Unpublished Post About Linux",
            slug='unpublished-post-about-linux',
            category=cls.category1,
            content="<p>Content about Linux</p>",
            is_published=False,
            created=timezone.now() - timedelta(days=6),
        )

        cls.category2entry1 = Entry.objects.create(
            title="Post About Django",
            slug='post-about-django',
            category=cls.category2,
            content="<p>Content about Django</p>",
            is_published=True,
            created=timezone.now() - timedelta(days=4),
        )

        cls.category2entry2 = Entry.objects.create(
            title="Second Post About Django",
            slug='second-post-about-django',
            category=cls.category2,
            content="<p>Content about Django</p>",
            is_published=True,
        )

        cls.category3entry = Entry.objects.create(
            title="Unpublished Post",
            slug='unpublished-post',
            category=cls.category3,
            content="<p>Unpublished content</p>",
            is_published=False,
            created=timezone.now() - timedelta(days=2),
        )

    def test_number_of_published_entries(self):
        self.assertEqual(Entry.objects.published().count(), 3)

    def test_number_of_active_categories(self):
        self.assertEqual(
            list(Category.objects.active().values()),
            [
                {
                    'id': 2,
                    'title': 'Django',
                    'slug': 'django',
                    'entries_count': 2,
                },
                {
                    'id': 1,
                    'title': 'Linux',
                    'slug': 'linux',
                    'entries_count': 1,
                },
            ],
        )

    def test_blog_index_view(self):
        response = self.client.get(reverse('blog:index'))
        self.assertEqual(response.status_code, 200)

    def test_blog_category_index_view(self):
        response = self.client.get(self.category1.get_absolute_url())
        self.assertEqual(response.status_code, 200)

    def test_blog_category_index_view_empty(self):
        response = self.client.get(self.category3.get_absolute_url())
        self.assertEqual(response.status_code, 200)

        response = self.client.get(self.category4.get_absolute_url())
        self.assertEqual(response.status_code, 200)

    def test_blog_entry_view(self):
        response = self.client.get(self.category1entry1.get_absolute_url())
        self.assertEqual(response.status_code, 200)

    def test_blog_entry_view_unpublished(self):
        response = self.client.get(self.category1entry2.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_blog_index_json_view(self):
        response = self.client.get(reverse('blog:index.json'))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIsNone(payload['data']['category'])
        self.assertEqual(
            [entry['slug'] for entry in payload['data']['entries']],
            [
                self.category2entry2.slug,
                self.category2entry1.slug,
                self.category1entry1.slug,
            ],
        )
        self.assertEqual(
            payload['data']['categories'],
            [
                {'title': 'Django', 'slug': 'django', 'entries_count': 2},
                {'title': 'Linux', 'slug': 'linux', 'entries_count': 1},
            ],
        )
        first_entry = payload['data']['entries'][0]
        self.assertEqual(first_entry['title'], self.category2entry2.title)
        self.assertEqual(first_entry['category'], {'title': 'Django', 'slug': 'django'})
        self.assertEqual(first_entry['content'], self.category2entry2.content)
        self.assertEqual(first_entry['identifier'], self.category2entry2.get_identifier())

    def test_blog_category_index_json_view(self):
        response = self.client.get(reverse('blog:category.json', args=[self.category1.slug]))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['data']['category'], {'title': 'Linux', 'slug': 'linux'})
        self.assertEqual(
            [entry['slug'] for entry in payload['data']['entries']],
            [self.category1entry1.slug],
        )

    def test_blog_category_index_json_view_empty_and_missing(self):
        for cat in (self.category3, self.category4):
            response = self.client.get(reverse('blog:category.json', args=[cat.slug]))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['data']['entries'], [])

        missing = self.client.get(reverse('blog:category.json', args=['does-not-exist']))
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()['errors'][0]['code'], 'NOT FOUND')

    def test_blog_entry_json_view(self):
        url = reverse(
            'blog:entry.json',
            args=[self.category1.slug, self.category1entry1.slug],
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        payload = response.json()['data']
        self.assertEqual(payload['category'], {'title': 'Linux', 'slug': 'linux'})
        self.assertEqual(payload['entry']['slug'], self.category1entry1.slug)
        self.assertEqual(payload['entry']['content'], self.category1entry1.content)
        self.assertEqual(payload['entry']['seo_description'], 'Content about Linux')
        self.assertEqual(
            payload['categories'],
            [
                {'title': 'Django', 'slug': 'django', 'entries_count': 2},
                {'title': 'Linux', 'slug': 'linux', 'entries_count': 1},
            ],
        )

    def test_blog_entry_json_view_unpublished(self):
        url = reverse(
            'blog:entry.json',
            args=[self.category1.slug, self.category1entry2.slug],
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['errors'][0]['code'], 'NOT FOUND')

        User = get_user_model()
        superuser = User.objects.create_superuser('admin', 'admin@example.com', 'admin')
        self.client.force_login(superuser)
        auth_response = self.client.get(url)
        self.assertEqual(auth_response.status_code, 200)
        self.assertEqual(auth_response.json()['data']['entry']['slug'], self.category1entry2.slug)

    def test_blog_json_views_method_not_allowed(self):
        urls = [
            reverse('blog:index.json'),
            reverse('blog:category.json', args=[self.category1.slug]),
            reverse('blog:entry.json', args=[self.category1.slug, self.category1entry1.slug]),
        ]
        for url in urls:
            response = self.client.post(url)
            self.assertEqual(response.status_code, 405)
            self.assertEqual(response.json()['errors'][0]['code'], 'NOT ALLOWED')

    def test_blog_feed(self):
        response = self.client.get(reverse('blog:feed'))
        self.assertEqual(response.status_code, 200)

    def test_blog_entry_admin_list_view(self):
        User = get_user_model()
        User.objects.create_superuser('admin', 'admin@example.com', 'admin')
        self.client.login(username='admin', password='admin')
        response = self.client.get(reverse('admin:blog_entry_changelist'))
        self.assertEqual(response.status_code, 200)

    def test_blog_entry_admin_change_view(self):
        User = get_user_model()
        User.objects.create_superuser('admin', 'admin@example.com', 'admin')
        self.client.login(username='admin', password='admin')
        entry = Entry.objects.first()
        response = self.client.get(reverse('admin:blog_entry_change', args=[entry.pk]))
        self.assertEqual(response.status_code, 200)
