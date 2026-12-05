from __future__ import annotations

import pytest

from textual.app import App, ComposeResult
from textual.widgets import Label, ListItem, ListView


class EmptyListViewApp(App[None]):
    def compose(self) -> ComposeResult:
        yield ListView()


async def test_listview_pop_empty_raises_index_error():
    app = EmptyListViewApp()
    async with app.run_test() as pilot:
        listview = pilot.app.query_one(ListView)
        with pytest.raises(IndexError) as excinfo:
            listview.pop()
        assert "pop from empty list" in str(excinfo.value)


class ListViewApp(App[None]):
    def __init__(self, initial_index: int | None = None):
        super().__init__()
        self.initial_index = initial_index
        self.highlighted = []

    def compose(self) -> ComposeResult:
        yield ListView(
            ListItem(Label("0")),
            ListItem(Label("1")),
            ListItem(Label("2")),
            ListItem(Label("3")),
            ListItem(Label("4")),
            ListItem(Label("5")),
            ListItem(Label("6")),
            ListItem(Label("7")),
            ListItem(Label("8")),
            initial_index=self.initial_index,
        )

    def _on_list_view_highlighted(self, message: ListView.Highlighted) -> None:
        if message.item is None:
            self.highlighted.append(None)
        else:
            self.highlighted.append(str(message.item.children[0].content))


async def test_listview_remove_items() -> None:
    """Regression test for https://github.com/Textualize/textual/issues/4735"""
    app = ListViewApp()
    async with app.run_test() as pilot:
        listview = pilot.app.query_one(ListView)
        assert len(listview) == 9
        await listview.remove_items(range(4, 9))
        assert len(listview) == 4


@pytest.mark.parametrize(
    "initial_index, pop_index, expected_new_index, expected_highlighted",
    [
        (2, 2, 2, ["2", "3"]),  # Remove highlighted item
        (0, 0, 0, ["0", "1"]),  # Remove first item when highlighted
        (8, None, 7, ["8", "7"]),  # Remove last item when highlighted
        (4, 2, 3, ["4", "4"]),  # Remove item before the highlighted index
        (4, -2, 4, ["4"]),  # Remove item after the highlighted index
    ],
)
async def test_listview_pop_updates_index_and_highlighting(
    initial_index, pop_index, expected_new_index, expected_highlighted
) -> None:
    """Regression test for https://github.com/Textualize/textual/issues/5114"""
    app = ListViewApp(initial_index)
    async with app.run_test() as pilot:
        listview = pilot.app.query_one(ListView)

        await listview.pop(pop_index)
        await pilot.pause()

        assert listview.index == expected_new_index
        assert listview._nodes[expected_new_index].highlighted is True
        assert app.highlighted == expected_highlighted


@pytest.mark.parametrize(
    "initial_index, remove_indices, expected_new_index, expected_highlighted",
    [
        (2, [2], 2, ["2", "3"]),  # Remove highlighted item
        (0, [0], 0, ["0", "1"]),  # Remove first item when highlighted
        (8, [-1], 7, ["8", "7"]),  # Remove last item when highlighted
        (4, [2, 1], 2, ["4", "4"]),  # Remove items before the highlighted index
        (4, [-2, 5], 4, ["4"]),  # Remove items after the highlighted index
        (4, range(0, 9), None, ["4", None]),  # Remove all items
    ],
)
async def test_listview_remove_items_updates_index_and_highlighting(
    initial_index, remove_indices, expected_new_index, expected_highlighted
) -> None:
    """Regression test for https://github.com/Textualize/textual/issues/5114"""
    app = ListViewApp(initial_index)
    async with app.run_test() as pilot:
        listview = pilot.app.query_one(ListView)

        await listview.remove_items(remove_indices)
        await pilot.pause()

        assert listview.index == expected_new_index
        if expected_new_index is not None:
            assert listview._nodes[expected_new_index].highlighted is True
        assert app.highlighted == expected_highlighted


class NestedListViewApp(App[None]):
    """A ListView containing a nested ListView inside its first item."""

    def compose(self) -> ComposeResult:
        yield ListView(
            ListItem(ListView(ListItem(Label("inner"), id="inner-item")), id="first"),
            ListItem(Label("second"), id="second"),
            ListItem(Label("third"), id="third"),
            id="outer",
        )


class NestedListViewLastItemApp(App[None]):
    """A ListView containing a nested ListView inside its last item."""

    def compose(self) -> ComposeResult:
        yield ListView(
            ListItem(Label("first"), id="first"),
            ListItem(Label("second"), id="second"),
            ListItem(ListView(ListItem(Label("inner"), id="inner-item")), id="third"),
            id="outer",
        )


def _direct_child_ids(list_view: ListView) -> list[str | None]:
    """The ids of the ListView's direct children, ignoring nested items."""
    return [child.id for child in list_view.children]


async def test_listview_pop_nested_list_removes_own_child() -> None:
    """Regression test for https://github.com/Textualize/textual/issues/6804

    `pop` must resolve its index against the ListView's own children, not
    against every ListItem in the subtree.
    """
    app = NestedListViewApp()
    async with app.run_test() as pilot:
        outer = app.query_one("#outer", ListView)
        assert _direct_child_ids(outer) == ["first", "second", "third"]

        await outer.pop(1)
        await pilot.pause()

        assert _direct_child_ids(outer) == ["first", "third"]
        # The item in the nested list must be untouched.
        assert app.query_one("#inner-item", ListItem).id == "inner-item"


async def test_listview_pop_last_nested_list_removes_own_child() -> None:
    """Regression test for https://github.com/Textualize/textual/issues/6804

    `pop()` with no index must remove the ListView's own last child, even
    when that child contains a nested ListView.
    """
    app = NestedListViewLastItemApp()
    async with app.run_test() as pilot:
        outer = app.query_one("#outer", ListView)
        assert _direct_child_ids(outer) == ["first", "second", "third"]

        await outer.pop()
        await pilot.pause()

        assert _direct_child_ids(outer) == ["first", "second"]
        # The nested list went away with its parent item.
        assert len(app.query("#inner-item")) == 0


async def test_listview_pop_out_of_range_raises_index_error() -> None:
    """Regression test for https://github.com/Textualize/textual/issues/6804"""
    app = NestedListViewApp()
    async with app.run_test() as pilot:
        outer = app.query_one("#outer", ListView)

        with pytest.raises(IndexError):
            outer.pop(3)
        with pytest.raises(IndexError):
            outer.pop(-4)
        assert _direct_child_ids(outer) == ["first", "second", "third"]


async def test_listview_remove_items_nested_list_removes_own_children() -> None:
    """Regression test for https://github.com/Textualize/textual/issues/6804"""
    app = NestedListViewApp()
    async with app.run_test() as pilot:
        outer = app.query_one("#outer", ListView)

        await outer.remove_items([1])
        await pilot.pause()

        assert _direct_child_ids(outer) == ["first", "third"]
        assert app.query_one("#inner-item", ListItem).id == "inner-item"


if __name__ == "__main__":
    app = ListViewApp()
    app.run()
