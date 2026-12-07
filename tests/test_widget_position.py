from PySide6.QtCore import QRect, QSize

from kliqo.widget_position import edge_positions

AREA = QRect(0, 25, 1440, 875)
RAIL, PANEL = QSize(52, 200), QSize(330, 300)


def test_right_edge_places_panel_to_the_left_of_the_rail():
    rail, panel = edge_positions(AREA, RAIL, PANEL, "right", "center")
    assert rail.x() == AREA.right() + 1 - RAIL.width()
    assert panel.x() + PANEL.width() + 8 == rail.x()
    assert rail.y() == AREA.y() + (AREA.height() - RAIL.height()) // 2


def test_left_edge_and_custom_offset_stay_inside_the_screen():
    rail, panel = edge_positions(AREA, RAIL, PANEL, "left", "custom", offset=1.0)
    assert rail.x() == 0
    assert rail.y() + RAIL.height() == AREA.bottom() + 1
    assert panel.y() + PANEL.height() <= AREA.bottom() + 1
