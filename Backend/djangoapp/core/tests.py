from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from .models import MarketChain


class MarketChainAPITests(APITestCase):
    """
    Test suite for the MarketChain API endpoint.
    """

    def setUp(self):
        """
        Set up initial data for tests. This runs before each test method.
        """
        self.chain1 = MarketChain.objects.create(name="Test Chain 1")
        self.chain2 = MarketChain.objects.create(name="Test Chain 2")
        self.list_create_url = reverse('marketchain-list') # Default name from DRF router

    def test_list_market_chains(self):
        """
        Ensure we can retrieve a list of market chains.
        """
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]['name'], self.chain1.name)

    def test_retrieve_market_chain(self):
        """
        Ensure we can retrieve a single market chain by its ID.
        """
        detail_url = reverse('marketchain-detail', kwargs={'pk': self.chain1.pk})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], self.chain1.name)

    def test_create_market_chain(self):
        """
        Ensure we can create a new market chain.
        """
        data = {'name': 'New Test Chain'}
        response = self.client.post(self.list_create_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(MarketChain.objects.count(), 3)
        self.assertEqual(MarketChain.objects.get(id=response.data['id']).name, 'New Test Chain')
