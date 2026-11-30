import importlib.util
from pathlib import Path
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text


def test_additive_upgrade_keeps_existing_order(tmp_path):
    engine=create_engine(f'sqlite:///{tmp_path / "legacy.db"}')
    with engine.begin() as connection:
        context=MigrationContext.configure(connection)
        def upgrade(filename):
            path=Path('app/database/migrations/versions') / filename
            spec=importlib.util.spec_from_file_location('migration_under_test',path)
            module=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with Operations.context(context): module.upgrade()
        upgrade('0001_initial.py')
        connection.execute(text("INSERT INTO shopping_sessions (id,session_token,preferred_language,status,created_at,updated_at) VALUES ('legacy-session','hash','auto','active',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
        connection.execute(text("INSERT INTO orders (id,session_id,order_number,status,subtotal,total_amount,created_at,updated_at) VALUES ('legacy-order','legacy-session','BS-LEGACY','confirmed',5800,5800,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
        upgrade('0002_demo_features.py')
        upgrade('0003_delivery_reconfirmation.py')
        connection.execute(text('SELECT delivery_confirmed_at FROM checkout_drafts'))
        order=connection.execute(text("SELECT * FROM orders WHERE id='legacy-order'")).mappings().one()
        assert order['total_amount']==5800 and order['subtotal']==5800
        assert order['billing_name']=='' and order['shipping_amount']==0
        assert order['payment_method']=='cash_on_delivery'
    engine.dispose()
