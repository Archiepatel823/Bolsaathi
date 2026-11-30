import asyncio
import logging
from google.genai import types
from app.schemas.tools import SCHEMAS
from app.services.commerce import dispatch
from app.core.exceptions import DomainError

log = logging.getLogger('bolsaathi')


def declarations():
    return [types.FunctionDeclaration(name=name, description=(f'Prepare user confirmation for {name}; does not execute.' if name in {'place_order', 'cancel_order', 'request_return'} else name.replace('_', ' ')), parameters_json_schema=schema.model_json_schema()) for name, schema in SCHEMAS.items()]


async def execute_tool(token, call, consent=None):
    try:
        if call.name == 'confirm_order':
            if not consent or not consent.authorized((call.args or {}).get('confirmation_id')):
                raise DomainError('Read the final summary first, then ask the user to say exactly confirm order, order confirm kar do, or use the Confirm button.', 409)
            result = await asyncio.to_thread(dispatch, token, call.name, call.args or {}, call.id, trusted=True)
            consent.consume()
        else:
            result = await asyncio.to_thread(dispatch, token, call.name, call.args or {}, call.id)
        return {'ok': True, 'data': result}
    except DomainError as exc:
        log.warning('Tool rejected operation=%s status=%s', call.name, exc.status)
        return {'ok': False, 'error': {'message': exc.message, 'status': exc.status}}
    except Exception:
        log.exception('Tool execution failed')
        return {'ok': False, 'error': {'message': 'Shopping service temporarily unavailable.'}}
