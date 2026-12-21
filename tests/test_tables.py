from bs4 import BeautifulSoup

from sec_qa.parse.tables import find_units, is_data_table, is_value, read_rows, structure_table


def rows_of(html: str):
    return read_rows(BeautifulSoup(html, "lxml").table)


def test_values():
    assert all(is_value(v) for v in ["$ (38)", "(1,234)", "4%", "—", "$ 2.97", "24,555"])
    assert not any(is_value(v) for v in ["2025", "9 years", "Revenue", "$"])


def test_units():
    assert find_units("Sales (dollars in millions):") == "dollars in millions"
    assert find_units("(In millions, except par value)") == "In millions, except par value"
    assert find_units("Total revenue") is None


def test_bullet_layout_is_not_a_data_table():
    assert not is_data_table(rows_of("<table><tr><td>•</td><td>Supply risk</td></tr></table>"))


def test_first_group_label_stays_a_row_and_text_columns_stay_apart():
    parsed = structure_table(
        rows_of("""<table>
      <tr><td>(In millions) Year Ended June 30,</td><td>2025</td><td>Life</td></tr>
      <tr><td>Intelligent Cloud</td></tr>
      <tr><td>Revenue</td><td>100</td><td>9 years</td></tr>
      <tr><td>Costs</td><td>(40)</td><td>4 years</td></tr>
    </table>""")
    )
    assert parsed["columns"] == ["2025", "Life"]
    assert parsed["rows"][0] == {"label": "Intelligent Cloud", "values": ["", ""]}
    assert parsed["rows"][1]["values"] == ["100", "9 years"]
