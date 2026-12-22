import copy
from typing import Optional, Union

# Link attributes that must never be copied/pickled by value: following them
# recurses once per sibling.  Copy and pickle instead go through a flat
# snapshot of the subtree (see Base._snapshot) and relink it iteratively.
_LINKS = frozenset(("_next", "_prev", "_parent", "_tail"))


def _blank(cls):
    """Create an uninitialised-but-linkable instance (no __init__ call)."""
    obj = cls.__new__(cls)
    obj._reset_links()
    return obj


def _restore_attrs(obj, attrs):
    """Restore copied state the way ``copy``/``pickle`` do by default.

    Instance attributes go straight into ``__dict__``, bypassing subclass
    descriptors and ``__setattr__``, which may reject or re-wrap stored values.
    """
    dict_attrs, slot_attrs = attrs
    obj.__dict__.update(dict_attrs)
    for name, value in slot_attrs.items():
        object.__setattr__(obj, name, value)


def _append_raw(parent, child):
    """O(1) append of a detached node, without validation."""
    child._attach(parent._end._prev, parent._end, parent)


class Base:
    _next: Union["End", "Node", "Base", None] = None
    _prev: Union["End", "Node", "Base", None] = None
    _parent: Optional["Node"] = None

    # -- Construction & link internals -------------------------------------------

    def __init__(self):
        self._reset_links()

    def _reset_links(self):
        self._next = self._prev = self._parent = None

    @property
    def _end(self) -> Union["End", "Node", "Base"]:
        return self

    @property
    def _start(self) -> Union["End", "Node", "Base"]:
        return self

    def _link_next(self, node: "Base"):
        if node is self:
            raise RuntimeError("same node")
        elif node is None:
            self._next = None
        else:
            self._next = node
            node._prev = self

    def _detach(self):
        if isinstance(self, End):
            raise RuntimeError("cannot remove a sentinel")
        end = self._end
        prev = self._prev
        next_link = end._next
        if prev is not None:
            if next_link is None:
                raise RuntimeError("missing next link")
            prev._link_next(next_link)
        self._prev = end._next = self._parent = None
        return self

    def _attach(self, prev: "Base", next_node: "Base", parent: "Node"):
        start = self._start
        end = self._end
        self._parent = parent
        prev._link_next(start)
        end._link_next(next_node)

    # -- Leaf traversal ----------------------------------------------------------

    def iter_descendants_preorder(self):
        """A leaf has no descendants; :class:`Node` overrides this."""
        return iter(())

    # -- Parent / ancestry queries -----------------------------------------------

    def ancestors(self):
        top = self._parent
        while top is not None:
            yield top
            top = top._parent

    def root_ancestor(self):
        top = self._parent
        while top is not None:
            cur = top._parent
            if cur is not None:
                top = cur
            else:
                return top

    def root_ancestor_or_self(self):
        top = self
        while top._parent is not None:
            top = top._parent
        return top

    def parent(self):
        return self._parent

    def root(self):
        """Return the topmost node, including this node when it is a root."""
        return self.root_ancestor_or_self()

    def iter_path_to_root(self):
        """Yield this node followed by its ancestors, up to the root."""
        top = self
        while top is not None:
            yield top
            top = top._parent

    def self_and_ancestors(self):
        """Compatibility alias for :meth:`iter_path_to_root`."""
        yield from self.iter_path_to_root()

    def iter_path_from_root(self):
        """Yield the path from the root down to this node."""
        path = list(self.iter_path_to_root())
        yield from reversed(path)

    # -- Sibling queries ---------------------------------------------------------

    def next_sibling(self):
        next_node = self._end._next
        if next_node is not None:
            if isinstance(next_node, End):
                assert (
                    next_node._parent is self._parent
                ), f"{next_node._parent} {self._parent}"
                return None
            return next_node

    def previous_sibling(self):
        prev = self._prev
        if prev is not None:
            if isinstance(prev, End):
                return prev._start
            elif self._parent is prev:
                return None
            return prev

    # -- Splicing ----------------------------------------------------------------

    def detach(self):
        """Detach this node from its parent, preserving its subtree."""
        return self._detach()

    def remove(self):
        """Compatibility alias for :meth:`detach`."""
        return self.detach()

    def move_before(self, reference):
        """Move this node before *reference* in its parent."""
        if reference is self:
            return self
        parent = reference.parent()
        if parent is not None:
            parent.insert_before(reference, self)
        return self

    def move_after(self, reference):
        """Move this node after *reference* in its parent."""
        if reference is self:
            raise ValueError("a node cannot be placed after itself")
        parent = reference.parent()
        if parent is not None:
            parent.insert_after(reference, self)
        return self

    def replace_with(self, node):
        """Replace this node in its parent; do nothing when it is a root."""
        parent = self._parent
        if parent is not None:
            parent.replace_child(node, self)

    # -- Copy / pickle -----------------------------------------------------------
    # Copying or pickling a node handles that node and its subtree only; the
    # result is detached (no parent, no siblings).  Subtrees are flattened
    # breadth-first, so there is no recursion along _next/_prev/_parent and the
    # sibling count / nesting depth are not limited by the recursion limit.

    def _own_attrs(self):
        """Return user state, including initialized slots from every subclass.

        Link fields are rebuilt by the tree snapshot machinery and must never
        be copied as ordinary attributes.
        """
        attrs = {k: v for k, v in vars(self).items() if k not in _LINKS}
        slot_attrs = {}
        for cls in type(self).__mro__:
            slots = cls.__dict__.get("__slots__", ())
            if isinstance(slots, str):
                slots = (slots,)
            for name in slots:
                if name in ("__dict__", "__weakref__"):
                    continue
                # Python mangles private slot names when the class is created.
                if name.startswith("__") and not name.endswith("__"):
                    name = f"_{cls.__name__.lstrip('_')}{name}"
                if name in _LINKS:
                    continue
                try:
                    slot_attrs[name] = getattr(self, name)
                except AttributeError:
                    # An uninitialized slot has no state to preserve.
                    pass
        return attrs, slot_attrs

    def _iter_children(self):
        return iter(())

    def _snapshot(self):
        """Return (nodes, items): subtree nodes in BFS order (self first) and,
        for each node after the first, (index of its parent in nodes, node)."""
        nodes = [self]
        items = []
        i = 0
        while i < len(nodes):
            for child in nodes[i]._iter_children():
                nodes.append(child)
                items.append((i, child))
            i += 1
        return nodes, items

    def __deepcopy__(self, memo):
        nodes, items = self._snapshot()
        copies = []
        # Register every copy first so node-valued attributes (including
        # back-references to the root) resolve to the new tree.
        for n in nodes:
            c = _blank(type(n))
            memo[id(n)] = c
            copies.append(c)
        for (pi, _), c in zip(items, copies[1:]):
            _append_raw(copies[pi], c)
        for n, c in zip(nodes, copies):
            _restore_attrs(c, copy.deepcopy(n._own_attrs(), memo))
        return copies[0]

    def __reduce__(self):
        _, items = self._snapshot()
        state = (
            self._own_attrs(),
            [(type(c), c._own_attrs(), pi) for pi, c in items],
        )
        return (_blank, (type(self),), state)

    def __setstate__(self, state):
        attrs, entries = state
        _restore_attrs(self, attrs)
        built = [self]
        for cls, a, pi in entries:
            c = _blank(cls)
            _restore_attrs(c, a)
            _append_raw(built[pi], c)
            built.append(c)


class Node(Base):

    # -- Construction & iteration hooks ------------------------------------------

    def __init__(self):
        self._reset_links()

    def _reset_links(self):
        self._tail = self._next = End(self)
        self._prev = self._parent = None

    def _iter_children(self):
        return self.children()

    @property
    def _end(self) -> Union["End", "Node", "Base"]:
        return self._tail

    # -- Child queries -----------------------------------------------------------

    def first_child(self):
        #  P  c ... ^P,  P  C ^C ... ^P,  P ^P
        next_node = self._next
        end = self._end
        if next_node is end:
            return None
        if next_node is None:
            raise RuntimeError("next expected")  # pragma: no cover
        if next_node._parent is not self:
            raise RuntimeError("unexpected parent")  # pragma: no cover
        assert not isinstance(next_node, End)
        return next_node

    def last_child(self):
        #  P  ... c  ^P,  P  ... C ^C  ^P,  P ^P
        prev = self._end._prev
        if prev is not self:
            assert prev is not None
            return prev._start

    def children(self):
        cur = self._next
        end = self._tail
        while cur is not None:
            if cur is end:
                break
            assert cur._parent is not cur
            assert cur._parent is self
            next_node = cur._end._next
            assert not isinstance(cur, End)
            # Base-derived leaves are valid children too; only Node instances
            # can themselves contain children.
            yield cur
            cur = next_node

    def __iter__(self):
        cur = self._next
        end = self._tail
        while cur is not None:
            if cur is end:
                break
            assert cur._parent is not cur
            assert cur._parent is self
            next_node = cur._end._next
            yield cur
            cur = next_node

    # -- Traversal queries -------------------------------------------------------

    def iter_descendants_preorder(self):
        """Yield all descendants in pre-order depth-first order."""
        stack = [iter(self)]
        while stack:
            try:
                node = next(stack[-1])
            except StopIteration:
                stack.pop()
                continue

            yield node
            if isinstance(node, Node):
                stack.append(iter(node))

    # -- Splicing ----------------------------------------------------------------

    def _insert_before(self, reference: Base | None, *nodes: Base):
        """Insert before a direct child, or append when reference is None."""
        # Validate everything before touching the tree: all-or-nothing.
        for n in nodes:
            if not isinstance(n, Base):
                raise TypeError(f"expected a tree node, got {type(n).__name__}")
            if isinstance(n, End):
                raise RuntimeError("cannot insert a sentinel")
        if reference is None:
            child = self._end
        else:
            child = self._require_child(reference, "reference")

        _nodes = [n for n in nodes if n is not child]
        # One node can only occupy one place; the last mention wins.
        last = {}
        for i, n in enumerate(_nodes):
            last[id(n)] = i
        _nodes = [n for i, n in enumerate(_nodes) if last[id(n)] == i]
        for n in _nodes:
            if n is self or any(a is n for a in self.ancestors()):
                raise RuntimeError("cannot insert a node into itself or its descendant")
        for n in _nodes:
            n._detach()

        prev = child._prev
        for n in _nodes:
            n._attach(prev, child, self)
            prev = n._end

    def insert_before(self, reference: Base, *nodes: Base):
        """Insert *nodes* immediately before an existing direct child.

        Use :meth:`prepend_child` or :meth:`append_child` for boundary
        insertion. The lower-level splice implementation lives in
        :meth:`_insert_before`.
        """
        if not nodes:
            raise TypeError("insert_before() requires at least one node")
        if not isinstance(reference, Base) or isinstance(reference, End):
            raise TypeError(
                "reference must be a non-sentinel child; use prepend_child() "
                "or append_child() for boundary insertion"
            )
        return self._insert_before(reference, *nodes)

    def _require_child(self, child: Base, argument: str = "child"):
        if not isinstance(child, Base) or isinstance(child, End):
            raise TypeError(f"{argument} must be a non-sentinel tree node")
        # _attach/_detach keep ``_parent`` exact, so this check is O(1).
        if child._parent is not self:
            raise RuntimeError("child not found")
        return child

    def insert_after(self, reference: Base, *nodes: Base):
        """Insert *nodes* immediately after a direct child of this parent."""
        if not nodes:
            raise TypeError("insert_after() requires a reference and at least one node")
        self._require_child(reference, "reference")

        # Keep a current next sibling in the batch instead of treating it as
        # the insertion anchor. This preserves the specified batch order.
        moving = tuple(node for node in nodes if node is not reference)
        moving_ids = {id(node) for node in moving}
        next_reference = reference.next_sibling()
        while next_reference is not None and id(next_reference) in moving_ids:
            next_reference = next_reference.next_sibling()
        return self._insert_before(next_reference, *moving)

    def append_child(self, *nodes: Base):
        self._insert_before(None, *nodes)

    def prepend_child(self, *nodes: Base):
        self._insert_before(self.first_child(), *nodes)

    def remove_child(self, child: Base):
        self._require_child(child)
        child.detach()

    def replace_child(self, new: Base, old: Base):
        self._require_child(old, "old child")
        if new is old:
            return
        if not isinstance(new, Base) or isinstance(new, End):
            raise TypeError("new child must be a non-sentinel tree node")

        # _insert_before validates the replacement before mutating either tree.
        self._insert_before(old, new)
        old.detach()

    def remove_children(self):
        while (child := self.first_child()) is not None:
            child.detach()


class End(Base):
    # A Sentinel for parent's boundary
    _next: Union["End", "Node", Base, None]
    _prev: Union["End", "Node", Base, None]  # Should have no None
    _parent: Node | None  # Should have no Optional

    # -- Sentinel construction ---------------------------------------------------

    def __init__(self, parent: Node):
        self._parent = parent
        self._prev = parent
        self._next = None

    @property
    def _start(self) -> Union["End", "Node", "Base"]:
        assert self._parent is not None
        return self._parent

    # -- Sibling query overrides -------------------------------------------------

    def previous_sibling(self):
        return self._start.previous_sibling()

    def next_sibling(self):
        return self._start.next_sibling()

    # -- Copy / pickle guards ----------------------------------------------------

    def __deepcopy__(self, memo):
        raise TypeError("a sentinel cannot be copied; copy its node instead")

    def __reduce__(self):
        raise TypeError("a sentinel cannot be pickled; pickle its node instead")
