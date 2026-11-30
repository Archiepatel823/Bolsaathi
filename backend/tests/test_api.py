from fastapi.testclient import TestClient
from app.main import app
from app.api import routes


def test_rest_workflow_and_errors(shop,monkeypatch):
    monkeypatch.setattr(routes,'dispatch',lambda token,name,args,key,trusted=False:shop(name,args,key,trusted))
    with TestClient(app) as client:
        headers={'Authorization':f'Bearer {shop.token}'}
        assert client.get('/api/v1/cart').status_code==401
        products=client.get('/api/v1/products',headers=headers).json()['data']['products']
        variant=products[0]['variant_id']
        assert client.post('/api/v1/cart/items',headers=headers,json={'variant_id':variant,'quantity':0}).status_code==422
        assert client.post('/api/v1/cart/items',headers=headers,json={'variant_id':variant,'quantity':1}).status_code==200
        client.put('/api/v1/checkout/delivery',headers=headers,json={'billing_name':'Demo Customer','delivery_address':'12 Demo Street, Pune 411001'})
        client.put('/api/v1/checkout/coupon',headers=headers,json={'code':'NONE'})
        proposal=client.post('/api/v1/orders',headers=headers).json()['data']
        order=client.post('/api/v1/confirmations',headers=headers,json={'confirmation_id':proposal['confirmation_id']}).json()['data']
        assert order['status']=='confirmed'
        assert client.get('/api/v1/orders',headers=headers).json()['data']['orders'][0]['id']==order['id']


def test_websocket_origin_rejected():
    from starlette.websockets import WebSocketDisconnect
    import pytest
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/api/v1/voice/session',headers={'origin':'https://untrusted.example'}): pass


def test_local_browser_cors_and_preflight():
    with TestClient(app) as client:
        for origin in ('http://localhost:5173', 'http://127.0.0.1:5173'):
            response = client.get('/api/v1/health', headers={'Origin': origin})
            assert response.headers['access-control-allow-origin'] == origin
            response = client.options('/api/v1/cart/items', headers={
                'Origin': origin, 'Access-Control-Request-Method': 'POST',
                'Access-Control-Request-Headers': 'authorization,content-type,idempotency-key',
            })
            assert response.status_code == 200
            assert response.headers['access-control-allow-origin'] == origin
        response = client.get('/api/v1/health', headers={'Origin': 'https://untrusted.example'})
        assert 'access-control-allow-origin' not in response.headers
