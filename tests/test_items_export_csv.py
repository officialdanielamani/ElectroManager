"""Export CSV from the items list: selected items or every match, formula-safe, permission aware."""
import csv
import io

from models import db, Role


def _rows(response):
    assert response.status_code == 200
    assert response.mimetype == 'text/csv'
    assert 'attachment' in response.headers['Content-Disposition']
    return list(csv.reader(io.StringIO(response.get_data(as_text=True).lstrip('﻿'))))


def test_export_selected_items(admin_client, make_item):
    first, _, third = make_item('Alpha', sku='A-1'), make_item('Beta'), make_item('Gamma', sku='G-3')
    rows = _rows(admin_client.get('/items/export-csv', query_string={'item_ids': f'{first},{third}'}))
    assert rows[0][0] == 'Name'
    assert 'SKU' in rows[0]
    assert sorted(r[0] for r in rows[1:]) == ['Alpha', 'Gamma']
    assert 'A-1' in [cell for r in rows[1:] for cell in r]


def test_export_without_selection_is_the_current_page(admin_client, make_item):
    for n in range(30):
        make_item(f'Item {n:02d}')
    make_item('Resistor 10k')
    assert len(_rows(admin_client.get('/items/export-csv', query_string={'per_page': 10}))) == 1 + 10
    page2 = _rows(admin_client.get('/items/export-csv', query_string={'per_page': 10, 'page': 2}))
    page1 = _rows(admin_client.get('/items/export-csv', query_string={'per_page': 10, 'page': 1}))
    assert len(page2) == 1 + 10 and not {r[0] for r in page1[1:]} & {r[0] for r in page2[1:]}
    assert len(_rows(admin_client.get('/items/export-csv', query_string={'per_page': 10, 'page': 4}))) == 1 + 1
    filtered = _rows(admin_client.get('/items/export-csv', query_string={'search': 'Resistor'}))
    assert [r[0] for r in filtered[1:]] == ['Resistor 10k']


def test_export_cells_cannot_run_as_formulas(admin_client, make_item):
    item = make_item('=HYPERLINK("http://evil.example")', sku='+1+1')
    rows = _rows(admin_client.get('/items/export-csv', query_string={'item_ids': str(item)}))
    assert rows[1][0].startswith("'=")
    assert "'+1+1" in rows[1]


def test_export_hides_columns_the_user_may_not_view(app, make_user, login, make_item):
    item = make_item('Capacitor', sku='C-1', price=2.5)
    with app.app_context():
        role = Role.query.filter_by(name='Viewer').one()
        perms = role.get_permissions()
        perms.setdefault('items', {}).update(view=True, view_price=False, view_info=False)
        role.set_permissions(perms)
        db.session.commit()
    make_user('plain', role='Viewer')
    rows = _rows(login('plain').get('/items/export-csv', query_string={'item_ids': str(item)}))
    assert rows[1][0] == 'Capacitor'
    assert not {'SKU', 'Type/Model', 'Category', 'Location', 'Price/Unit', 'Total Price'} & set(rows[0])
    assert 'C-1' not in rows[1]


def test_export_requires_login(app):
    response = app.test_client().get('/items/export-csv')
    assert response.status_code == 302


def test_items_list_shows_delete_button_by_role(app, admin_client, make_user, login, make_item):
    item = make_item('Diode')
    uuid = _uuid(app, item)
    assert f'/item/{uuid}/delete' in admin_client.get('/items').get_data(as_text=True)
    with app.app_context():
        role = Role.query.filter_by(name='Viewer').one()
        perms = role.get_permissions()
        perms.setdefault('items', {}).update(view=True, delete=False)
        role.set_permissions(perms)
        db.session.commit()
    make_user('nodelete', role='Viewer')
    assert f'/item/{uuid}/delete' not in login('nodelete').get('/items').get_data(as_text=True)


def _uuid(app, item_id):
    from models import Item
    with app.app_context():
        return db.session.get(Item, item_id).uuid
