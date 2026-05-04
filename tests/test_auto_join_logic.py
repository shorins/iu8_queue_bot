from src.services import client_service


def test_insert_user_at_position_2():
    text = "🍦 Очередь «Тест»\n1. User1 (@u1)"
    new_text, inserted = client_service.maybe_insert_user_at_position(text, "Sergey", "shorinss", 2)
    assert inserted is True
    assert new_text.splitlines()[2] == "2. Sergey (@shorinss)"


def test_insert_user_at_position_4_after_threshold():
    text = "🍦 Очередь «Тест»\n1. User1 (@u1)\n2. User2 (@u2)\n3. User3 (@u3)"
    new_text, inserted = client_service.maybe_insert_user_at_position(text, "Sergey", "shorinss", 4)
    assert inserted is True
    assert new_text.splitlines()[4] == "4. Sergey (@shorinss)"


def test_not_inserted_before_threshold():
    text = "🍦 Очередь «Тест»\n1. User1 (@u1)"
    new_text, inserted = client_service.maybe_insert_user_at_position(text, "Sergey", "shorinss", 3)
    assert inserted is False
    assert new_text == text


def test_no_duplicate_insert():
    text = "🍦 Очередь «Тест»\n1. User1 (@u1)\n2. Sergey (@shorinss)"
    new_text, inserted = client_service.maybe_insert_user_at_position(text, "Sergey", "shorinss", 3)
    assert inserted is False
    assert new_text == text

