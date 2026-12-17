import uuid
from typing import Literal

from app.schemas import CodingKata, ConceptBlock, ElaiCapsule, ElaiPrepRequest, Flashcard
from app.services.llm_client import llm_client
from app.services.skill_katas import build_env_module, detect_skill_environment, env_tutor_lessons
from app.store import store


LevelTier = Literal["Introduction", "Beginner", "Intermediate", "Advanced"]


def _resolve_user_skill_level(associate, account, target_skill: str) -> tuple[int, LevelTier, int]:
    """Determine user's current proficiency score, tier label (0% = Introduction, 75%+ = Advanced), and target level."""
    current = 0
    target = 80

    for g in associate.gaps:
        if g.skill.lower() == target_skill.lower() or target_skill.lower() in g.skill.lower():
            current = g.current_level
            target = g.required_level
            break
    else:
        for sk, val in (associate.current_skills or {}).items():
            if sk.lower() == target_skill.lower() or target_skill.lower() in sk.lower():
                current = val
                break
        for item in account.skill_rubric:
            if item.skill.lower() == target_skill.lower():
                target = item.target_proficiency
                break

    if current <= 20:
        tier: LevelTier = "Introduction"
    elif current < 50:
        tier = "Beginner"
    elif current < 75:
        tier = "Intermediate"
    else:
        tier = "Advanced"
    return current, tier, target


def _fc(prefix: str, idx: int, front: str, back: str, difficulty: str = "Core") -> Flashcard:
    return Flashcard(id=f"fc-{prefix}-{idx}", front=front, back=back, difficulty=difficulty)


# ---------------------------------------------------------------------------
# Rich Level-Adapted Study Modules (Beginner / Intermediate / Advanced)
# ---------------------------------------------------------------------------
SKILL_CURRICULUM: dict[str, dict[LevelTier, dict]] = {
    "Python": {
        "Beginner": {
            "concepts": [
                ConceptBlock(
                    title="1. Safe Dictionary & Input Access",
                    explanation="Never index an untrusted dict with d['key'] blindly—use .get(key, default) and isinstance() checks so malformed inputs raise a clear ValueError instead of crashing unexpectedly.",
                    code_example="def parse_user(raw: dict) -> str:\n    if not isinstance(raw, dict):\n        raise ValueError('Expected a dict')\n    name = raw.get('name', '').strip()\n    if not name:\n        raise ValueError('Missing name')\n    return name",
                ),
                ConceptBlock(
                    title="2. List Comprehensions & Filtering",
                    explanation="Use list comprehensions with clear guard conditions to filter and transform collections cleanly without mutating the input list.",
                    code_example="active_scores = [int(x) for x in scores if isinstance(x, (int, float)) and x >= 0]",
                ),
                ConceptBlock(
                    title="3. Explicit Error Handling (try/except)",
                    explanation="Catch specific exceptions (ValueError, TypeError) rather than bare 'except:', so real bugs are never hidden.",
                    code_example="try:\n    amount = float(raw_amount)\nexcept (TypeError, ValueError) as exc:\n    raise ValueError('Invalid number') from exc",
                ),
            ],
            "pitfalls": [
                "Using mutable default arguments like def fn(items=[]): instead of None",
                "Catching bare Exception or except: without handling or re-raising",
                "Assuming dict keys always exist without .get() or validation",
            ],
            "flashcards": [
                _fc("py-b", 1, "Why should you avoid `def add_item(x, items=[]):` in Python?", "Default mutable arguments are created once at function definition and shared across every call. Use `items=None` and initialize `items = []` inside.", "Core"),
                _fc("py-b", 2, "What is the difference between `d['k']` and `d.get('k')`?", "`d['k']` raises KeyError if missing, while `d.get('k', default)` safely returns the default value.", "Core"),
                _fc("py-b", 3, "Why catch `(ValueError, TypeError)` instead of bare `except:`?", "Bare except swallows SystemExit/KeyboardInterrupt and hides real logic bugs.", "Edge Case"),
            ],
            "kata": CodingKata(
                title="Safe Expense Normalizer (Beginner Python)",
                language="python",
                interview_question="How do you safely validate and aggregate untrusted numeric input in Python?",
                prompt=(
                    "Implement `summarize_expenses(items: list) -> dict`:\n"
                    "- Raise `ValueError` if `items` is not a list.\n"
                    "- Each item should be a dict with non-empty `category` and numeric `amount > 0`.\n"
                    "- Skip/count invalid items in `invalid_count`, sum valid amounts per category in `totals`, and return `{'totals': dict, 'invalid_count': int}`."
                ),
                starter_code=(
                    "def summarize_expenses(items: list) -> dict:\n"
                    "    # TODO: Validate items is a list, safely parse category & amount > 0,\n"
                    "    # and return {'totals': {...}, 'invalid_count': int}.\n"
                    "    pass\n"
                ),
                sample_strong_answer=(
                    "We validate that items is a list upfront using isinstance, safely extract fields with .get(), "
                    "wrap float conversion in try/except (TypeError, ValueError), reject non-positive amounts as boundary edge cases, "
                    "and aggregate valid totals without mutating inputs."
                ),
                sample_strong_code=(
                    "def summarize_expenses(items: list) -> dict:\n"
                    "    if not isinstance(items, list):\n"
                    "        raise ValueError('items must be a list')\n"
                    "    totals = {}\n"
                    "    invalid_count = 0\n"
                    "    for item in items:\n"
                    "        try:\n"
                    "            cat = str(item.get('category', '')).strip()\n"
                    "            amt = float(item.get('amount'))\n"
                    "            if not cat or amt <= 0:\n"
                    "                invalid_count += 1\n"
                    "                continue\n"
                    "            totals[cat] = round(totals.get(cat, 0.0) + amt, 2)\n"
                    "        except (AttributeError, TypeError, ValueError):\n"
                    "            invalid_count += 1\n"
                    "    return {'totals': totals, 'invalid_count': invalid_count}\n"
                ),
                sample_weak_answer="Loop through items and add item['amount'] to a dict.",
                sample_weak_code="def summarize_expenses(items: list) -> dict:\n    return {'totals': {}, 'invalid_count': 0}\n",
                test_cases=[
                    "res = summarize_expenses([{'category': 'Cloud', 'amount': 12.5}, {'category': 'Cloud', 'amount': 7.5}, {'category': '', 'amount': 5}])\nassert res == {'totals': {'Cloud': 20.0}, 'invalid_count': 1}",
                    "assert summarize_expenses([]) == {'totals': {}, 'invalid_count': 0}",
                ],
                expected_concepts=["isinstance validation", "try/except ValueError", "safe dict access"],
            ),
        },
        "Intermediate": {
            "concepts": [
                ConceptBlock(
                    title="1. Retry & Backoff Patterns",
                    explanation="Network and API calls fail transiently. Wrap flaky operations with bounded retries, explicit exception filtering, and input validation on max_attempts.",
                    code_example="def retry_call(fn, max_attempts: int = 3):\n    if max_attempts < 1:\n        raise ValueError('max_attempts >= 1')\n    for attempt in range(max_attempts):\n        try:\n            return fn()\n        except RuntimeError:\n            if attempt == max_attempts - 1:\n                raise",
                ),
                ConceptBlock(
                    title="2. Generators for Memory Efficiency",
                    explanation="When streaming large logs or datasets, yield records lazily instead of loading the entire list into RAM.",
                    code_example="def iter_valid(rows):\n    for r in rows:\n        if r:\n            yield r",
                ),
                ConceptBlock(
                    title="3. Dataclasses & Type Hints",
                    explanation="Use type annotations and Pydantic/dataclasses at service boundaries to catch schema mismatches early.",
                    code_example="from dataclasses import dataclass\n\n@dataclass(frozen=True)\nclass Metric:\n    name: str\n    value: float",
                ),
            ],
            "pitfalls": [
                "Retrying non-idempotent POST requests blindly without deduplication",
                "Loading multi-GB files into memory instead of streaming with generators",
                "Missing upper bounds on retry counts or cache sizes",
            ],
            "flashcards": [
                _fc("py-i", 1, "When should you use a generator (`yield`) over returning a list?", "When processing large or streaming datasets where holding all items in memory at once would spike RAM.", "Core"),
                _fc("py-i", 2, "Why does `functools.wraps` matter when writing Python decorators?", "It preserves the wrapped function's `__name__`, `__doc__`, and signature metadata for debugging and FastAPI/pytest introspection.", "Deep Dive"),
                _fc("py-i", 3, "What edge cases must a retry wrapper guard against?", "`max_attempts < 1`, non-callable `fn`, and preserving/re-raising the final exception after attempts exhaust.", "Edge Case"),
            ],
            "kata": CodingKata(
                title="Resilient Retry Wrapper (Intermediate Python)",
                language="python",
                interview_question="How do you design a safe retry helper in Python without swallowing the root error?",
                prompt=(
                    "Implement `execute_with_retry(fn, max_attempts: int = 3)`:\n"
                    "- Raise `ValueError` if `not callable(fn)` or `max_attempts < 1`.\n"
                    "- Call `fn()` up to `max_attempts` times.\n"
                    "- If `fn()` succeeds, return `{'ok': True, 'attempts': count, 'result': value}`.\n"
                    "- If all attempts fail, raise the last exception."
                ),
                starter_code=(
                    "def execute_with_retry(fn, max_attempts: int = 3) -> dict:\n"
                    "    # TODO: Validate fn & max_attempts, retry on exception,\n"
                    "    # return {'ok': True, 'attempts': n, 'result': val} or re-raise.\n"
                    "    pass\n"
                ),
                sample_strong_answer=(
                    "We validate callable(fn) and max_attempts >= 1 at the boundary, track attempt count in a bounded loop, "
                    "catch transient exceptions inside try/except, and re-raise the last exception when retries exhaust so errors are never swallowed."
                ),
                sample_strong_code=(
                    "def execute_with_retry(fn, max_attempts: int = 3) -> dict:\n"
                    "    if not callable(fn):\n"
                    "        raise ValueError('fn must be callable')\n"
                    "    if max_attempts < 1:\n"
                    "        raise ValueError('max_attempts must be >= 1')\n"
                    "    last_exc = None\n"
                    "    for attempt in range(1, max_attempts + 1):\n"
                    "        try:\n"
                    "            res = fn()\n"
                    "            return {'ok': True, 'attempts': attempt, 'result': res}\n"
                    "        except Exception as exc:\n"
                    "            last_exc = exc\n"
                    "    raise last_exc\n"
                ),
                sample_weak_answer="Just put a while loop around fn().",
                sample_weak_code="def execute_with_retry(fn, max_attempts: int = 3) -> dict:\n    return {'ok': True, 'attempts': 1, 'result': fn()}\n",
                test_cases=[
                    "calls = {'n': 0}\ndef flaky():\n    calls['n'] += 1\n    if calls['n'] < 3: raise RuntimeError('temp')\n    return 'done'\nassert execute_with_retry(flaky, 3) == {'ok': True, 'attempts': 3, 'result': 'done'}",
                    "try:\n    execute_with_retry(lambda: (_ for _ in ()).throw(RuntimeError('fail')), 2)\n    assert False\nexcept RuntimeError:\n    pass",
                ],
                expected_concepts=["boundary validation", "bounded retry loop", "exception propagation"],
            ),
        },
        "Advanced": {
            "concepts": [
                ConceptBlock(
                    title="1. O(1) TTL Cache Eviction & Bounded Memory",
                    explanation="Unbounded caches cause OOM crashes in long-running services. Combine OrderedDict (LRU) with explicit max_size and TTL expiration checks on read.",
                    code_example="from collections import OrderedDict\n\n# Move accessed key to end -> LRU eviction from front via popitem(last=False)",
                ),
                ConceptBlock(
                    title="2. Thread-Safety & GIL Nuances",
                    explanation="Python's GIL protects single bytecode ops, NOT compound read-modify-write sequences. Use locks or atomic structures when sharing state across threads.",
                    code_example="import threading\nlock = threading.Lock()\nwith lock:\n    cache[key] = value",
                ),
            ],
            "pitfalls": [
                "Assuming Python's GIL makes compound dictionary check-then-set operations atomic",
                "Allowing caches to grow without max_size or TTL eviction",
            ],
            "flashcards": [
                _fc("py-a", 1, "Why doesn't the GIL make `if k not in d: d[k] = compute()` thread-safe?", "Multiple threads can pass the `not in` check before acquiring/releasing the GIL, causing duplicate writes or race conditions.", "Deep Dive"),
                _fc("py-a", 2, "How do you achieve O(1) get/put in an LRU cache in Python?", "Use `collections.OrderedDict` (`move_to_end` on access, `popitem(last=False)` on overflow).", "Core"),
            ],
            "kata": CodingKata(
                title="Bounded TTL Cache (Advanced Python)",
                language="python",
                interview_question="How do you implement an O(1) bounded LRU cache with TTL expiry in Python?",
                prompt=(
                    "Implement class `TTLCache` with `__init__(self, max_size: int, ttl_sec: float)`, `set(self, key, value, now_ts: float)`, and `get(self, key, now_ts: float)`:\n"
                    "- Validate `max_size >= 1` and `ttl_sec > 0`.\n"
                    "- Expire entries when `now_ts - created_ts >= ttl_sec` (return `None`).\n"
                    "- Evict least-recently-used key when exceeding `max_size`."
                ),
                starter_code=(
                    "from collections import OrderedDict\n\n"
                    "class TTLCache:\n"
                    "    def __init__(self, max_size: int, ttl_sec: float):\n"
                    "        # TODO: Validate bounds and initialize OrderedDict\n"
                    "        pass\n\n"
                    "    def set(self, key, value, now_ts: float):\n"
                    "        pass\n\n"
                    "    def get(self, key, now_ts: float):\n"
                    "        pass\n"
                ),
                sample_strong_answer=(
                    "We validate max_size >= 1 and ttl_sec > 0 at initialization, use OrderedDict for O(1) LRU eviction via move_to_end and popitem(last=False), "
                    "and enforce lazy TTL expiry on get with clean exception handling for invalid configuration."
                ),
                sample_strong_code=(
                    "from collections import OrderedDict\n\n"
                    "class TTLCache:\n"
                    "    def __init__(self, max_size: int, ttl_sec: float):\n"
                    "        if max_size < 1 or ttl_sec <= 0:\n"
                    "            raise ValueError('Invalid cache configuration')\n"
                    "        self.max_size = max_size\n"
                    "        self.ttl_sec = ttl_sec\n"
                    "        self._data = OrderedDict()\n\n"
                    "    def set(self, key, value, now_ts: float):\n"
                    "        if key in self._data:\n"
                    "            self._data.move_to_end(key)\n"
                    "        self._data[key] = (value, float(now_ts))\n"
                    "        if len(self._data) > self.max_size:\n"
                    "            self._data.popitem(last=False)\n\n"
                    "    def get(self, key, now_ts: float):\n"
                    "        if key not in self._data:\n"
                    "            return None\n"
                    "        val, ts = self._data[key]\n"
                    "        if float(now_ts) - ts >= self.ttl_sec:\n"
                    "            del self._data[key]\n"
                    "            return None\n"
                    "        self._data.move_to_end(key)\n"
                    "        return val\n"
                ),
                sample_weak_answer="Store keys in a regular Python dict.",
                sample_weak_code="class TTLCache:\n    def __init__(self, max_size, ttl_sec): self.d = {}\n    def set(self, k, v, t): self.d[k] = v\n    def get(self, k, t): return self.d.get(k)\n",
                test_cases=[
                    "c = TTLCache(2, 10.0)\nc.set('a', 1, 0)\nc.set('b', 2, 1)\nassert c.get('a', 2) == 1\nc.set('c', 3, 3)\nassert c.get('b', 4) is None",
                    "c = TTLCache(2, 5.0)\nc.set('x', 9, 0)\nassert c.get('x', 6.0) is None",
                ],
                expected_concepts=["OrderedDict LRU", "TTL expiry boundary", "bounded memory validation"],
            ),
        },
    },
    "React": {
        "Beginner": {
            "concepts": [
                ConceptBlock(
                    title="1. Immutable State Updates",
                    explanation="React detects state changes by reference equality. Never mutate arrays/objects directly with .push() or obj.x = y; always create a new copy with spread or .map()/.filter().",
                    code_example="setItems(prev => [...prev, newItem]);\nsetItems(prev => prev.filter(item => item.id !== removeId));",
                ),
                ConceptBlock(
                    title="2. Stable Keys in Lists",
                    explanation="Always pass a unique, stable `key` prop (like `item.id`) instead of array index when rendering lists, so React preserves input focus and component state on reorder/delete.",
                    code_example="{users.map(u => <UserRow key={u.id} user={u} />)}",
                ),
                ConceptBlock(
                    title="3. Controlled Inputs & Derived State",
                    explanation="Avoid storing derived values (like `filteredCount`) in separate useState—compute them directly during render from your source state.",
                    code_example="const filtered = items.filter(i => i.name.includes(query));",
                ),
            ],
            "pitfalls": [
                "Mutating state arrays directly with items.push() instead of creating a new array",
                "Using array index as key on dynamic lists that add/remove/reorder items",
                "Duplicating derived state in useEffect instead of computing during render",
            ],
            "flashcards": [
                _fc("react-b", 1, "Why shouldn't you mutate React state directly (`arr.push(x)`)?", "React compares object references (`Object.is`). Mutating the same array keeps the same reference, so React may skip re-rendering.", "Core"),
                _fc("react-b", 2, "Why avoid using array `index` as the `key` prop when items can be deleted?", "Shifting indices cause React to reuse DOM/state from the wrong item.", "Edge Case"),
                _fc("react-b", 3, "When should you use functional state updates `setCount(c => c + 1)`?", "Whenever the next state depends on the previous state, preventing stale closures during batched updates.", "Core"),
            ],
            "kata": CodingKata(
                title="Immutable State Task Manager (JavaScript/React Logic)",
                language="javascript",
                interview_question="How do you manage immutable state updates cleanly in React without mutating original arrays?",
                prompt=(
                    "Implement `applyTaskAction(tasks, action)` in JavaScript:\n"
                    "- Validate `Array.isArray(tasks)` and `action && action.type` (throw Error otherwise).\n"
                    "- Support `{ type: 'ADD', id, title }` (return a NEW array without mutating `tasks`).\n"
                    "- Support `{ type: 'TOGGLE', id }` (flip `done` immutably).\n"
                    "- Support `{ type: 'REMOVE', id }` (filter out matching item)."
                ),
                starter_code=(
                    "function applyTaskAction(tasks, action) {\n"
                    "  // TODO: Validate inputs, handle ADD, TOGGLE, REMOVE immutably\n"
                    "  // without mutating the original tasks array.\n"
                    "}\n"
                ),
                sample_strong_answer=(
                    "React relies on immutable state transitions and reference equality so re-renders trigger reliably. "
                    "We validate inputs at the reducer boundary, avoid mutating state with push or direct property assignment, "
                    "and return fresh array copies via spread, map, and filter with explicit error handling for unknown actions."
                ),
                sample_strong_code=(
                    "function applyTaskAction(tasks, action) {\n"
                    "  if (!Array.isArray(tasks) || !action || !action.type) {\n"
                    "    throw new Error('Invalid tasks or action');\n"
                    "  }\n"
                    "  if (action.type === 'ADD') {\n"
                    "    if (!action.id || !action.title) throw new Error('Missing id or title');\n"
                    "    return [...tasks, { id: action.id, title: action.title, done: false }];\n"
                    "  }\n"
                    "  if (action.type === 'TOGGLE') {\n"
                    "    return tasks.map(t => (t.id === action.id ? { ...t, done: !t.done } : t));\n"
                    "  }\n"
                    "  if (action.type === 'REMOVE') {\n"
                    "    return tasks.filter(t => t.id !== action.id);\n"
                    "  }\n"
                    "  throw new Error('Unsupported action type');\n"
                    "}\n"
                ),
                sample_weak_answer="Push the new item onto tasks and return tasks.",
                sample_weak_code="function applyTaskAction(tasks, action) {\n  tasks.push(action);\n  return tasks;\n}\n",
                test_cases=[
                    "const orig = [{ id: '1', title: 'Read', done: false }]; const next = applyTaskAction(orig, { type: 'ADD', id: '2', title: 'Code' }); assert.strictEqual(orig.length, 1); assert.strictEqual(next.length, 2);",
                    "const toggled = applyTaskAction([{ id: '1', title: 'Read', done: false }], { type: 'TOGGLE', id: '1' }); assert.strictEqual(toggled[0].done, true);",
                    "assert.throws(() => applyTaskAction(null, { type: 'ADD' }));",
                ],
                expected_concepts=["immutability", "reducer pattern", "reference equality", "input validation"],
            ),
        },
        "Intermediate": {
            "concepts": [
                ConceptBlock(
                    title="1. useEffect Cleanup & Race Condition Prevention",
                    explanation="When fetching async data on search input changes, stale responses can arrive out of order. Always use an AbortController or cancelled flag inside the useEffect cleanup function.",
                    code_example="useEffect(() => {\n  const ctrl = new AbortController();\n  fetch(`/api/search?q=${q}`, { signal: ctrl.signal }).then(...);\n  return () => ctrl.abort();\n}, [q]);",
                ),
                ConceptBlock(
                    title="2. Memoization (useMemo / useCallback)",
                    explanation="Only wrap expensive calculations or callbacks passed to memoized children (`React.memo`). Overusing memo everywhere adds complexity without speed gains.",
                    code_example="const sorted = useMemo(() => [...rows].sort(byScore), [rows]);",
                ),
            ],
            "pitfalls": [
                "Fetching inside useEffect without cleanup, causing stale responses to overwrite newer queries",
                "Missing dependencies in useEffect dependency arrays causing stale closures",
            ],
            "flashcards": [
                _fc("react-i", 1, "How do you prevent race conditions when firing API calls inside `useEffect`?", "Return a cleanup function that aborts the in-flight request via `AbortController` or ignores stale responses using a `cancelled` flag.", "Core"),
                _fc("react-i", 2, "Why shouldn't you wrap every single component in `React.memo`?", "Shallow prop comparisons still cost CPU; `React.memo` only helps when a component renders often with identical props and heavy subtrees.", "Deep Dive"),
            ],
            "kata": CodingKata(
                title="Stale-Response Safe Query Selector (JavaScript)",
                language="javascript",
                interview_question="How do you guard against stale async race conditions and excessive re-renders in React state?",
                prompt=(
                    "Implement `reconcileSearchState(state, event)`:\n"
                    "- Validate `state` and `event.type`.\n"
                    "- On `REQUEST`: increment `latestRequestId`, set `loading: true`.\n"
                    "- On `SUCCESS`: ONLY update `results` and set `loading: false` if `event.requestId === state.latestRequestId` (ignore stale responses!)."
                ),
                starter_code=(
                    "function reconcileSearchState(state, event) {\n"
                    "  // TODO: Guard invalid inputs, increment latestRequestId on REQUEST,\n"
                    "  // and ignore out-of-order stale SUCCESS events.\n"
                    "}\n"
                ),
                sample_strong_answer=(
                    "In React async search hooks, out-of-order network responses cause stale UI bugs. "
                    "We guard against race conditions by tracking latestRequestId or AbortController cleanup in useEffect, "
                    "discarding stale responses whose requestId does not match the active request, and preserving immutable state."
                ),
                sample_strong_code=(
                    "function reconcileSearchState(state, event) {\n"
                    "  if (!state || !event || !event.type) {\n"
                    "    throw new Error('Invalid state or event');\n"
                    "  }\n"
                    "  if (event.type === 'REQUEST') {\n"
                    "    return { ...state, loading: true, latestRequestId: (state.latestRequestId || 0) + 1 };\n"
                    "  }\n"
                    "  if (event.type === 'SUCCESS') {\n"
                    "    if (event.requestId !== state.latestRequestId) {\n"
                    "      return state;\n"
                    "    }\n"
                    "    return { ...state, loading: false, results: Array.isArray(event.results) ? event.results : [] };\n"
                    "  }\n"
                    "  throw new Error('Unknown event');\n"
                    "}\n"
                ),
                sample_weak_answer="Overwrite state.results whenever fetch finishes.",
                sample_weak_code="function reconcileSearchState(state, event) {\n  return { ...state, results: event.results || [] };\n}\n",
                test_cases=[
                    "const s1 = reconcileSearchState({ latestRequestId: 1, loading: true, results: ['old'] }, { type: 'REQUEST' }); assert.strictEqual(s1.latestRequestId, 2); const stale = reconcileSearchState(s1, { type: 'SUCCESS', requestId: 1, results: ['stale'] }); assert.deepStrictEqual(stale.results, ['old']);",
                    "const fresh = reconcileSearchState({ latestRequestId: 2, loading: true, results: [] }, { type: 'SUCCESS', requestId: 2, results: ['ok'] }); assert.deepStrictEqual(fresh.results, ['ok']); assert.strictEqual(fresh.loading, false);",
                ],
                expected_concepts=["race condition guard", "immutability", "useEffect cleanup"],
            ),
        },
        "Advanced": {
            "concepts": [
                ConceptBlock(
                    title="1. Context Splitting & Render Isolation",
                    explanation="Putting fast-changing state (like cursor/input) in the same React Context as static config forces every consumer to re-render. Split state vs dispatch contexts or use external stores.",
                    code_example="const StateCtx = createContext(null);\nconst DispatchCtx = createContext(null);",
                ),
                ConceptBlock(
                    title="2. Optimistic UI Rollbacks",
                    explanation="Apply optimistic changes immediately for snappy UX, store the previous snapshot, and roll back cleanly if the server request fails.",
                    code_example="const prev = items;\nsetItems(next);\ntry { await api.save(next); } catch { setItems(prev); }",
                ),
            ],
            "pitfalls": [
                "Passing inline `{ value, setValue }` objects to Context.Provider without useMemo",
                "Failing to restore previous state snapshot on optimistic update failure",
            ],
            "flashcards": [
                _fc("react-a", 1, "Why does `<Ctx.Provider value={{ user, update }}>` cause unnecessary consumer re-renders?", "A new object literal is allocated on every parent render, failing reference equality for all `useContext` subscribers.", "Deep Dive"),
                _fc("react-a", 2, "How do you safely handle failed optimistic UI updates?", "Capture the previous immutable snapshot before updating, and revert to that snapshot (or reconcile with server truth) inside the `catch` block.", "Edge Case"),
            ],
            "kata": CodingKata(
                title="Optimistic UI Snapshot & Rollback Manager (JavaScript)",
                language="javascript",
                interview_question="How do you implement optimistic UI updates with safe rollback in React?",
                prompt=(
                    "Implement `applyOptimistic(items, newItem, failFlag)`:\n"
                    "- Validate `Array.isArray(items)` and `newItem && newItem.id`.\n"
                    "- Snapshot `previous = [...items]`, apply optimistic append, and if `failFlag` is true, return `{ rolledBack: true, items: previous }`.\n"
                    "- Otherwise return `{ rolledBack: false, items: [...items, newItem] }`."
                ),
                starter_code=(
                    "function applyOptimistic(items, newItem, failFlag) {\n"
                    "  // TODO: Validate inputs, snapshot previous items, handle optimistic update\n"
                    "  // and clean rollback when failFlag is true.\n"
                    "}\n"
                ),
                sample_strong_answer=(
                    "For high-responsiveness React UIs, we use optimistic updates with immutable snapshots: "
                    "we validate inputs, capture the prior state snapshot before rendering the optimistic change, "
                    "and roll back cleanly on API error while splitting contexts and using memo/profiler to prevent excess re-renders."
                ),
                sample_strong_code=(
                    "function applyOptimistic(items, newItem, failFlag) {\n"
                    "  if (!Array.isArray(items) || !newItem || !newItem.id) {\n"
                    "    throw new Error('Invalid optimistic update payload');\n"
                    "  }\n"
                    "  const previous = [...items];\n"
                    "  const optimistic = [...items, newItem];\n"
                    "  if (failFlag) {\n"
                    "    return { rolledBack: true, items: previous };\n"
                    "  }\n"
                    "  return { rolledBack: false, items: optimistic };\n"
                    "}\n"
                ),
                sample_weak_answer="Update the array directly and leave it if API fails.",
                sample_weak_code="function applyOptimistic(items, newItem) {\n  items.push(newItem);\n  return { items };\n}\n",
                test_cases=[
                    "const ok = applyOptimistic([{ id: 1 }], { id: 2 }, false); assert.strictEqual(ok.rolledBack, false); assert.strictEqual(ok.items.length, 2);",
                    "const rb = applyOptimistic([{ id: 1 }], { id: 2 }, true); assert.strictEqual(rb.rolledBack, true); assert.strictEqual(rb.items.length, 1);",
                    "assert.throws(() => applyOptimistic(null, { id: 1 }, false));",
                ],
                expected_concepts=["optimistic snapshot", "rollback safety", "immutability"],
            ),
        },
    },
}


# Curated domain skills that share clean Beginner/Intermediate/Advanced adaptation
BASE_CURATED_SKILLS = {
    "Spring Security JWT": {
        "concepts": [
            ConceptBlock(
                title="1. Stateless FilterChain Architecture",
                explanation="In Spring Security, JWTs are validated inside a custom OncePerRequestFilter placed before UsernamePasswordAuthenticationFilter. No HTTP session is created (SessionCreationPolicy.STATELESS).",
                code_example="http.sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))\n    .addFilterBefore(jwtFilter, UsernamePasswordAuthenticationFilter.class);",
            ),
            ConceptBlock(
                title="2. Strict Claims & Signature Hardening",
                explanation="Always pin the allowed signing algorithm (e.g. RS256), and explicitly verify issuer (`iss`), expiration (`exp`), and non-empty RBAC `roles` claims.",
                code_example="if payload['iss'] != expected_issuer:\n    raise ValueError('Untrusted issuer')",
            ),
            ConceptBlock(
                title="3. Instant Token Revocation",
                explanation="Because JWTs are stateless, pair short access token TTLs (5-15 min) with a Redis `jti` denylist so compromised or logged-out tokens are rejected immediately.",
                code_example="if redis.exists(f'revoked:{jti}'):\n    raise ValueError('Token revoked')",
            ),
        ],
        "pitfalls": [
            "Accepting 'alg=none' or skipping issuer/expiry validation",
            "Granting access when 'roles' claim is missing or empty",
            "Using long-lived JWTs with no revocation mechanism",
        ],
        "flashcards": [
            _fc("jwt", 1, "Where does JWT validation run in Spring Security?", "Inside a OncePerRequestFilter registered before UsernamePasswordAuthenticationFilter.", "Core"),
            _fc("jwt", 2, "How do you revoke a stateless JWT immediately on logout?", "Keep access TTL short and store the token's `jti` in a Redis denylist until expiry.", "Deep Dive"),
            _fc("jwt", 3, "Why reject tokens without an explicit algorithm allowlist?", "To stop `alg=none` and RS256-to-HS256 key-confusion forgery attacks.", "Edge Case"),
        ],
        "kata": CodingKata(
            title="Stateless JWT Claims & Expiry Validator",
            language="python",
            interview_question="How do you harden stateless JWT validation in an API gateway? Implement validate_jwt_claims(payload, expected_issuer, now_ts).",
            prompt=(
                "Implement `validate_jwt_claims(payload: dict, expected_issuer: str, now_ts: int) -> dict`:\n"
                "- Raise `ValueError` if `payload` is not a dict or missing `sub`, `iss`, `exp`.\n"
                "- Verify `payload['iss'] == expected_issuer` and `payload['exp'] > now_ts`.\n"
                "- Ensure `roles` is a non-empty list, otherwise raise `ValueError`.\n"
                "- Return `{'valid': True, 'sub': payload['sub'], 'roles': payload['roles']}`."
            ),
            starter_code=(
                "def validate_jwt_claims(payload: dict, expected_issuer: str, now_ts: int) -> dict:\n"
                "    # TODO: Validate payload type, required claims (sub, iss, exp),\n"
                "    # issuer match, expiry boundary, and non-empty roles list.\n"
                "    pass\n"
            ),
            sample_strong_answer=(
                "We validate JWT signatures and claims inside a stateless OncePerRequestFilter before "
                "UsernamePasswordAuthenticationFilter. We pin RS256 signatures, validate issuer (iss) "
                "and expiry (exp) boundaries explicitly, enforce non-empty RBAC roles, and back short TTLs "
                "with a Redis jti denylist for immediate revocation and error handling."
            ),
            sample_strong_code=(
                "def validate_jwt_claims(payload: dict, expected_issuer: str, now_ts: int) -> dict:\n"
                "    if not isinstance(payload, dict):\n"
                "        raise ValueError('Payload must be a dict')\n"
                "    for field in ('sub', 'iss', 'exp'):\n"
                "        if field not in payload or payload[field] is None:\n"
                "            raise ValueError(f'Missing required claim: {field}')\n"
                "    if payload['iss'] != expected_issuer:\n"
                "        raise ValueError('Invalid token issuer')\n"
                "    if int(payload['exp']) <= int(now_ts):\n"
                "        raise ValueError('Token expired')\n"
                "    roles = payload.get('roles')\n"
                "    if not isinstance(roles, list) or len(roles) == 0:\n"
                "        raise ValueError('Missing RBAC roles')\n"
                "    return {'valid': True, 'sub': payload['sub'], 'roles': roles}\n"
            ),
            sample_weak_answer="We just decode the JWT string and let the user in.",
            sample_weak_code="def validate_jwt_claims(payload: dict, expected_issuer: str, now_ts: int) -> dict:\n    return {'valid': True, 'sub': payload.get('sub'), 'roles': []}\n",
            test_cases=[
                "res = validate_jwt_claims({'sub': 'u1', 'iss': 'bfsi-auth', 'exp': 2000, 'roles': ['TRADER']}, 'bfsi-auth', 1500); assert res['valid'] is True and res['sub'] == 'u1'",
                "try:\n    validate_jwt_claims({'sub': 'u1', 'iss': 'bfsi-auth', 'exp': 1000, 'roles': ['TRADER']}, 'bfsi-auth', 1500)\n    assert False, 'Expected expiry error'\nexcept ValueError:\n    pass",
                "try:\n    validate_jwt_claims({'sub': 'u1', 'iss': 'evil', 'exp': 2000, 'roles': ['TRADER']}, 'bfsi-auth', 1500)\n    assert False, 'Expected issuer error'\nexcept ValueError:\n    pass",
            ],
            expected_concepts=["explicit claim validation", "issuer pinning", "expiry boundary", "rbac role check"],
        ),
    },
    "Async Concurrency": {
        "concepts": [
            ConceptBlock(
                title="1. Bounded Fan-Out with Semaphores",
                explanation="Unbounded parallel tasks can exhaust DB connection pools and crash downstream APIs. Always wrap concurrent calls in an asyncio.Semaphore(max_concurrency).",
                code_example="sem = asyncio.Semaphore(5)\nasync with sem:\n    return await call_service(item)",
            ),
            ConceptBlock(
                title="2. Per-Task Error Isolation",
                explanation="In batch async execution, one failing item shouldn't abort valid sibling items. Wrap each task's execution in try/except and return structured status.",
                code_example="try:\n    return {'ok': True, 'value': await worker(item)}\nexcept Exception as exc:\n    return {'ok': False, 'error': str(exc)}",
            ),
        ],
        "pitfalls": [
            "Unbounded asyncio.gather exhausting DB connection pools",
            "Missing try/except per worker task crashing the entire batch",
        ],
        "flashcards": [
            _fc("async", 1, "Why is unbounded `asyncio.gather()` dangerous in microservices?", "It opens too many concurrent connections at once, exhausting DB pools and triggering cascading timeouts.", "Core"),
            _fc("async", 2, "How do you prevent race conditions on concurrent account updates?", "Use optimistic locking (`@Version`), atomic DB conditional updates, and idempotency keys.", "Deep Dive"),
        ],
        "kata": CodingKata(
            title="Bounded Async Batch Executor",
            language="python",
            interview_question="How do you prevent downstream connection-pool exhaustion during parallel fan-out? Implement run_bounded(items, worker, max_concurrency).",
            prompt=(
                "Implement `async def run_bounded(items: list, worker, max_concurrency: int = 3) -> list`:\n"
                "- Raise `ValueError` if `max_concurrency < 1`.\n"
                "- Return `[]` if `items` is empty.\n"
                "- Use `asyncio.Semaphore(max_concurrency)` and isolate per-item exceptions."
            ),
            starter_code=(
                "import asyncio\n\n"
                "async def run_bounded(items: list, worker, max_concurrency: int = 3) -> list:\n"
                "    # TODO: Validate max_concurrency, guard empty items, use asyncio.Semaphore,\n"
                "    # and isolate per-item exceptions with try/except.\n"
                "    pass\n"
            ),
            sample_strong_answer=(
                "We bound concurrent fan-out using asyncio.Semaphore to protect connection pools, "
                "validate max_concurrency >= 1, guard empty inputs, attach explicit timeouts, and isolate "
                "per-task exceptions inside try/except to prevent batch crashes or race conditions."
            ),
            sample_strong_code=(
                "import asyncio\n\n"
                "async def run_bounded(items: list, worker, max_concurrency: int = 3) -> list:\n"
                "    if max_concurrency < 1:\n"
                "        raise ValueError('max_concurrency must be >= 1')\n"
                "    if not items:\n"
                "        return []\n"
                "    sem = asyncio.Semaphore(max_concurrency)\n\n"
                "    async def guarded(item):\n"
                "        async with sem:\n"
                "            try:\n"
                "                val = await worker(item)\n"
                "                return {'ok': True, 'value': val}\n"
                "            except Exception as exc:\n"
                "                return {'ok': False, 'error': str(exc)}\n\n"
                "    return await asyncio.gather(*(guarded(i) for i in items))\n"
            ),
            sample_weak_answer="Just run asyncio.gather on everything at once.",
            sample_weak_code="import asyncio\nasync def run_bounded(items: list, worker, max_concurrency: int = 3) -> list:\n    return [{'ok': True, 'value': await worker(i)} for i in items]\n",
            test_cases=[
                "import asyncio\nasync def ok_w(x):\n    await asyncio.sleep(0.01)\n    return x * 2\nout = asyncio.run(run_bounded([1, 2, 3], ok_w, 2))\nassert [r['value'] for r in out] == [2, 4, 6]",
                "import asyncio\nasync def flaky(x):\n    if x == 2: raise RuntimeError('boom')\n    return x\nout = asyncio.run(run_bounded([1, 2], flaky, 2))\nassert out[0]['ok'] is True and out[1]['ok'] is False",
                "import asyncio\nassert asyncio.run(run_bounded([], lambda x: x, 2)) == []",
            ],
            expected_concepts=["asyncio.Semaphore", "per-task error isolation", "edge case guard"],
        ),
    },
    "Kafka Event Streaming": {
        "concepts": [
            ConceptBlock(
                title="1. Consumer Idempotency & Deduplication",
                explanation="Kafka delivers at-least-once by default. Consumers must deduplicate by `event_id` (via outbox/inbox table or seen set) so redeliveries never double-process.",
                code_example="if event_id in seen_ids:\n    continue\nseen_ids.add(event_id)",
            ),
            ConceptBlock(
                title="2. Poison-Pill Isolation & Dead-Letter Topics",
                explanation="Malformed payloads must not block a partition in an infinite retry loop. Catch schema/validation errors and route bad events to a DLQ.",
                code_example="if not eid or amt <= 0:\n    rejected += 1\n    continue",
            ),
        ],
        "pitfalls": [
            "Committing offsets before downstream DB transaction completes",
            "Retrying malformed poison-pill events infinitely",
        ],
        "flashcards": [
            _fc("kafka", 1, "How do you guarantee ordering per customer in Kafka?", "Key messages by `customer_id` / `account_id` so all events for that entity map to the same partition.", "Core"),
            _fc("kafka", 2, "Why isn't producer idempotence enough for end-to-end exactly-once?", "If a consumer crashes after writing to DB but before committing offset, Kafka redelivers the message.", "Deep Dive"),
        ],
        "kata": CodingKata(
            title="Idempotent Event Consumer Deduplicator",
            language="python",
            interview_question="How do you ensure at-least-once Kafka consumer delivery never double-processes an event?",
            prompt=(
                "Implement `process_events(events: list, seen_ids: set) -> dict`:\n"
                "- Raise `ValueError` if `events` is not a list.\n"
                "- Count malformed/non-positive amount events in `rejected`.\n"
                "- Deduplicate using `seen_ids` and count duplicates in `skipped`.\n"
                "- Return `{'applied': int, 'skipped': int, 'rejected': int, 'total_applied': float}`."
            ),
            starter_code=(
                "def process_events(events: list, seen_ids: set) -> dict:\n"
                "    # TODO: Validate events list, reject malformed events, deduplicate by event_id,\n"
                "    # and sum total_applied safely.\n"
                "    pass\n"
            ),
            sample_strong_answer=(
                "Because Kafka guarantees at-least-once delivery, we enforce consumer idempotency using event_id deduplication, "
                "partition by entity key for ordering, commit offsets only after DB persistence, and route poison pills to a DLQ."
            ),
            sample_strong_code=(
                "def process_events(events: list, seen_ids: set) -> dict:\n"
                "    if not isinstance(events, list):\n"
                "        raise ValueError('events must be a list')\n"
                "    applied, skipped, rejected, total = 0, 0, 0, 0.0\n"
                "    for ev in events:\n"
                "        try:\n"
                "            eid = ev.get('event_id')\n"
                "            amt = float(ev.get('amount', 0))\n"
                "            if not eid or amt <= 0:\n"
                "                rejected += 1\n"
                "                continue\n"
                "            if eid in seen_ids:\n"
                "                skipped += 1\n"
                "                continue\n"
                "            seen_ids.add(eid)\n"
                "            total += amt\n"
                "            applied += 1\n"
                "        except (AttributeError, TypeError, ValueError):\n"
                "            rejected += 1\n"
                "    return {'applied': applied, 'skipped': skipped, 'rejected': rejected, 'total_applied': round(total, 2)}\n"
            ),
            sample_weak_answer="We just read from Kafka and add the amounts.",
            sample_weak_code="def process_events(events: list, seen_ids: set) -> dict:\n    return {'applied': len(events), 'skipped': 0, 'rejected': 0, 'total_applied': 0.0}\n",
            test_cases=[
                "seen = set()\nres = process_events([{'event_id': 'e1', 'amount': 100}, {'event_id': 'e1', 'amount': 100}, {'event_id': 'e2', 'amount': 50}], seen)\nassert res['applied'] == 2 and res['skipped'] == 1 and res['total_applied'] == 150.0",
                "res = process_events([{'event_id': '', 'amount': 10}, {'event_id': 'e3', 'amount': -5}], set())\nassert res['rejected'] == 2 and res['applied'] == 0",
            ],
            expected_concepts=["idempotency key", "poison pill handling", "validation guard"],
        ),
    },
}


def _level_adapted_generic_module(skill: str, tier: LevelTier, current: int, target: int) -> dict:
    """Build genuine level-adapted study concepts, flashcards, and coding kata for any custom skill."""
    if tier == "Beginner":
        concepts = [
            ConceptBlock(
                title=f"1. {skill} Fundamentals & Core Mental Model",
                explanation=(
                    f"At your current level ({current}%), focus on building a rock-solid foundation in {skill}. "
                    f"Every reliable {skill} module starts with clear input validation, predictable return types, and readable helper functions."
                ),
                code_example=f"# Core {skill} guard pattern\ndef handle_input(items: list):\n    if not isinstance(items, list):\n        raise ValueError('Expected list')\n    return [x for x in items if x]",
            ),
            ConceptBlock(
                title=f"2. Handling Invalid Inputs & Edge Cases in {skill}",
                explanation=(
                    f"Beginners often assume happy-path data. In {skill} interviews, explicitly check for empty lists, None values, "
                    "and invalid numeric ranges before executing core logic."
                ),
                code_example="try:\n    val = float(raw)\nexcept (TypeError, ValueError):\n    raise ValueError('Invalid value')",
            ),
        ]
        pitfalls = [
            f"Jumping straight into {skill} logic without validating input types or empty payloads",
            "Swallowing errors instead of raising descriptive exceptions",
        ]
        flashcards = [
            _fc("gen-b", 1, f"What should your {skill} function do first when receiving external input?", "Validate types, required fields, and boundary values before processing.", "Core"),
            _fc("gen-b", 2, f"How do you handle malformed entries in a {skill} batch without crashing?", "Wrap per-item parsing in try/except and track invalid items cleanly.", "Edge Case"),
        ]
    elif tier == "Intermediate":
        concepts = [
            ConceptBlock(
                title=f"1. Production Patterns & Error Isolation in {skill}",
                explanation=(
                    f"At Intermediate level ({current}% → target {target}%), interviewers expect clean separation of concerns, "
                    f"per-record error isolation, and clear status reporting in {skill}."
                ),
                code_example=f"# Production {skill} isolation\nfor item in records:\n    try:\n        process(item)\n    except ValueError:\n        failed += 1",
            ),
            ConceptBlock(
                title=f"2. Observability & Boundary Contracts in {skill}",
                explanation=(
                    f"Design {skill} interfaces to return structured summaries (processed count, rejected count, errors) "
                    "so callers and monitoring dashboards see partial failures immediately."
                ),
                code_example="return {'valid_count': valid, 'invalid_count': invalid}",
            ),
        ],
        pitfalls = [
            f"Failing an entire {skill} batch when one malformed item appears",
            "Mixing validation logic with business state mutation",
        ]
        flashcards = [
            _fc("gen-i", 1, f"How do you isolate bad records in a {skill} pipeline?", "Validate and catch per-record parsing errors inside try/except while logging/counting failures.", "Core"),
            _fc("gen-i", 2, f"What makes a {skill} API contract easy to debug in production?", "Explicit validation errors, structured summary responses, and deterministic edge-case handling.", "Deep Dive"),
        ]
    else:
        concepts = [
            ConceptBlock(
                title=f"1. Scalability & Defensive Architecture in {skill}",
                explanation=(
                    f"At Advanced level ({current}%), focus on latency, idempotency, memory bounds, and fail-safe degradation in {skill}."
                ),
                code_example="# Enforce strict bounds & deterministic error contracts\nif not isinstance(records, list):\n    raise ValueError('records must be a list')",
            ),
            ConceptBlock(
                title=f"2. Zero-Trust Validation & Chaos Readiness",
                explanation=(
                    f"Never trust upstream payloads in {skill}. Enforce strict schema bounds, guard against adversarial inputs, and cover boundary cases with tests."
                ),
                code_example="assert evaluate_payload([]) == {'valid_count': 0, 'invalid_count': 0}",
            ),
        ],
        pitfalls = [
            f"Overlooking scale/latency bounds and adversarial inputs in {skill}",
            "Lack of automated edge-case regression tests",
        ]
        flashcards = [
            _fc("gen-a", 1, f"What architectural trade-offs matter most when scaling {skill}?", "Consistency vs latency, bounded resource usage, and graceful degradation under partial failure.", "Deep Dive"),
            _fc("gen-a", 2, f"How do you verify {skill} resilience before client sign-off?", "Combine strict boundary assertions, fault-injection tests, and latency checks.", "Edge Case"),
        ]

    kata = CodingKata(
        title=f"{skill} ({tier}) Validation & Resilience Task",
        language="python",
        interview_question=f"[{tier}] How do you enforce strict input validation, edge-case guards, and error handling in {skill}?",
        prompt=(
            f"Implement `evaluate_payload(records: list) -> dict` for {skill}:\n"
            "- Raise `ValueError` if `records` is not a list.\n"
            "- Count valid items with non-empty `id` and numeric `score >= 0`.\n"
            "- Catch malformed entries safely and return `{'valid_count': int, 'invalid_count': int}`."
        ),
        starter_code=(
            "def evaluate_payload(records: list) -> dict:\n"
            "    # TODO: Validate records is a list, check id & score >= 0,\n"
            "    # and handle malformed entries safely.\n"
            "    pass\n"
        ),
        sample_strong_answer=(
            f"In {skill}, we enforce strict validation at the boundary, guard against invalid types and empty payloads, "
            "isolate malformed records inside try/except error handling, and verify edge cases with automated tests to protect reliability and latency."
        ),
        sample_strong_code=(
            "def evaluate_payload(records: list) -> dict:\n"
            "    if not isinstance(records, list):\n"
            "        raise ValueError('records must be a list')\n"
            "    valid, invalid = 0, 0\n"
            "    for rec in records:\n"
            "        try:\n"
            "            if rec.get('id') and float(rec.get('score', -1)) >= 0:\n"
            "                valid += 1\n"
            "            else:\n"
            "                invalid += 1\n"
            "        except (AttributeError, TypeError, ValueError):\n"
            "            invalid += 1\n"
            "    return {'valid_count': valid, 'invalid_count': invalid}\n"
        ),
        sample_weak_answer=f"We assume {skill} payloads are always clean and loop over them.",
        sample_weak_code="def evaluate_payload(records: list) -> dict:\n    return {'valid_count': len(records), 'invalid_count': 0}\n",
        test_cases=[
            "assert evaluate_payload([{'id': 'a', 'score': 90}, {'id': '', 'score': 10}]) == {'valid_count': 1, 'invalid_count': 1}",
            "assert evaluate_payload([]) == {'valid_count': 0, 'invalid_count': 0}",
        ],
        expected_concepts=["input validation", "exception handling", "boundary checks"],
    )
    return {
        "concepts": concepts,
        "pitfalls": pitfalls,
        "flashcards": flashcards,
        "kata": kata,
    }


def _ensure_six_plus_flashcards(skill: str, tier: LevelTier, cards: list[Flashcard]) -> list[Flashcard]:
    """Guarantee at least 6 rich, non-duplicate flashcards tailored to skill and level."""
    result = [c.model_copy() for c in cards]
    seen_fronts = {c.front.strip().lower() for c in result}

    supplements = [
        Flashcard(
            id=f"fc-sup-{uuid.uuid4().hex[:4]}-1",
            front=f"[{tier}] What is the primary role of {skill} in a production architecture?",
            back=f"{skill} enforces predictable behavior, clean contracts, and safe failure boundaries across application modules.",
            difficulty="Core",
        ),
        Flashcard(
            id=f"fc-sup-{uuid.uuid4().hex[:4]}-2",
            front=f"[{tier}] What input validation checks should always come first in {skill}?",
            back="Check for None/null values, expected data types (isinstance/Array.isArray), and empty collections before executing core logic.",
            difficulty="Core",
        ),
        Flashcard(
            id=f"fc-sup-{uuid.uuid4().hex[:4]}-3",
            front=f"[{tier}] How should exceptions be handled in {skill} functions?",
            back="Catch specific exceptions, preserve context (never swallow silently), and raise descriptive errors for invalid states.",
            difficulty="Deep Dive",
        ),
        Flashcard(
            id=f"fc-sup-{uuid.uuid4().hex[:4]}-4",
            front=f"[{tier}] What edge cases most commonly break {skill} code during interviews?",
            back="Empty lists/strings, boundary values (0, negative numbers, expired timestamps), and malformed dictionary/object payloads.",
            difficulty="Edge Case",
        ),
        Flashcard(
            id=f"fc-sup-{uuid.uuid4().hex[:4]}-5",
            front=f"[{tier}] How do you verify {skill} readiness before internal hiring sign-off?",
            back="Pair unit tests for happy paths and failure boundaries with clean, readable functions and bounded complexity.",
            difficulty="Deep Dive",
        ),
        Flashcard(
            id=f"fc-sup-{uuid.uuid4().hex[:4]}-6",
            front=f"[{tier}] What trade-off should you mention when asked about scaling {skill}?",
            back="Discuss memory vs. latency bounds, avoiding unbounded loops/fan-out, and isolating partial failures.",
            difficulty="Edge Case",
        ),
    ]
    for sup in supplements:
        if len(result) >= 6:
            break
        if sup.front.strip().lower() not in seen_fronts:
            seen_fronts.add(sup.front.strip().lower())
            result.append(sup)
    return result


def _introduction_module(skill: str, target: int) -> dict:
    """Dedicated 0% Introduction curriculum from absolute scratch."""
    concepts = [
        ConceptBlock(
            title=f"1. Welcome to {skill} (0% Introduction)",
            explanation=(
                f"Starting from 0% in {skill}? No problem! Before writing complex systems, understand the core idea: "
                f"{skill} lets you structure logic cleanly, validate inputs safely, and produce predictable outputs."
            ),
            code_example=(
                f"# Step 1: A clean, beginner-friendly function structure for {skill}\n"
                "def greet_and_check(name: str) -> str:\n"
                "    if not name or not name.strip():\n"
                "        raise ValueError('Name cannot be empty')\n"
                "    return f'Ready to learn, {name.strip()}!'"
            ),
        ),
        ConceptBlock(
            title=f"2. Building Blocks: Types, Conditions & Lists",
            explanation=(
                "Every program starts with three basic tools: storing data (variables/lists/dicts), making decisions (if/else), "
                "and repeating work safely (for loops). Always check if an input is empty before processing."
            ),
            code_example=(
                "def count_valid_items(items: list) -> int:\n"
                "    if not isinstance(items, list):\n"
                "        raise ValueError('Expected a list')\n"
                "    return sum(1 for item in items if item)"
            ),
        ),
        ConceptBlock(
            title=f"3. Your First Safe Error Check",
            explanation=(
                "Good engineers never let bad data crash their app silently. Wrap risky conversions (like turning text into numbers) "
                "in try/except so invalid input is caught gracefully."
            ),
            code_example=(
                "try:\n"
                "    score = int(raw_value)\n"
                "except (TypeError, ValueError):\n"
                "    score = 0"
            ),
        ),
    ]
    pitfalls = [
        f"Skipping basic type checks when starting {skill} from scratch",
        "Trying to memorize advanced frameworks before mastering functions & if/else guards",
        "Returning raw crashes instead of handling empty or missing inputs",
    ]
    flashcards = [
        _fc("intro", 1, f"Where do you start when learning {skill} from 0%?", "Start with input validation, small single-purpose functions, and handling empty/invalid values safely.", "Core"),
        _fc("intro", 2, "Why write `if not items:` at the top of a function?", "It is an early guard clause that handles empty inputs cleanly before any loop runs.", "Core"),
        _fc("intro", 3, "What does `try / except` do for beginners?", "It catches expected runtime errors (like invalid numbers) so your program handles bad data without crashing.", "Core"),
        _fc("intro", 4, "Why return a consistent dictionary or list structure?", "Callers and automated tests rely on predictable return keys and types.", "Deep Dive"),
        _fc("intro", 5, "How do you avoid mutating caller data unexpectedly?", "Build and return a new list/dict instead of modifying input arguments in place.", "Deep Dive"),
        _fc("intro", 6, "What is the fastest way to reach 50%+ from 0%?", "Read the intro concepts, flip all 6 flashcards, and complete the starter coding task.", "Edge Case"),
    ]
    kata = CodingKata(
        title=f"{skill} Introduction: Safe Record Counter",
        language="python",
        interview_question=f"[Introduction] How do you safely validate a list of items and handle invalid values in {skill}?",
        prompt=(
            f"Implement `evaluate_payload(records: list) -> dict` as your {skill} starter exercise:\n"
            "- Raise `ValueError` if `records` is not a list.\n"
            "- Count valid items with non-empty `id` and numeric `score >= 0`.\n"
            "- Catch malformed entries safely and return `{'valid_count': int, 'invalid_count': int}`."
        ),
        starter_code=(
            "def evaluate_payload(records: list) -> dict:\n"
            "    # TODO: Check isinstance(records, list), loop over records,\n"
            "    # and count valid vs invalid entries safely.\n"
            "    pass\n"
        ),
        sample_strong_answer=(
            f"Starting from {skill} fundamentals, we validate that records is a list using isinstance, "
            "guard against missing or negative fields, wrap parsing in try/except error handling, "
            "and test empty and malformed boundary cases cleanly."
        ),
        sample_strong_code=(
            "def evaluate_payload(records: list) -> dict:\n"
            "    if not isinstance(records, list):\n"
            "        raise ValueError('records must be a list')\n"
            "    valid, invalid = 0, 0\n"
            "    for rec in records:\n"
            "        try:\n"
            "            if rec.get('id') and float(rec.get('score', -1)) >= 0:\n"
            "                valid += 1\n"
            "            else:\n"
            "                invalid += 1\n"
            "        except (AttributeError, TypeError, ValueError):\n"
            "            invalid += 1\n"
            "    return {'valid_count': valid, 'invalid_count': invalid}\n"
        ),
        sample_weak_answer="Loop over records and count them.",
        sample_weak_code="def evaluate_payload(records: list) -> dict:\n    return {'valid_count': len(records), 'invalid_count': 0}\n",
        test_cases=[
            "assert evaluate_payload([{'id': 'a', 'score': 90}, {'id': '', 'score': 10}]) == {'valid_count': 1, 'invalid_count': 1}",
            "assert evaluate_payload([]) == {'valid_count': 0, 'invalid_count': 0}",
        ],
        expected_concepts=["input validation", "exception handling", "boundary checks"],
    )
    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def _select_curriculum(skill: str, tier: LevelTier, current: int, target: int) -> dict:
    env = detect_skill_environment(skill)

    # 1. Exact Python / React curriculum match
    for key, tiers in SKILL_CURRICULUM.items():
        if key.lower() == skill.lower() or key.lower() in skill.lower() or skill.lower() in key.lower():
            if tier == "Introduction" and "Beginner" in tiers:
                beg = tiers["Beginner"]
                intro_block = ConceptBlock(
                    title=f"0. Introduction to {skill} (Starting from {current}%)",
                    explanation=(
                        f"Welcome! Since your current {skill} level is {current}%, we begin from fundamentals "
                        f"before tackling {target}% target complexity."
                    ),
                    code_example=beg["concepts"][0].code_example if beg["concepts"] else "",
                )
                return {
                    "concepts": [intro_block, *beg["concepts"]],
                    "pitfalls": list(beg["pitfalls"]),
                    "flashcards": _ensure_six_plus_flashcards(skill, tier, beg["flashcards"]),
                    "kata": beg["kata"].model_copy(),
                }
            mod = tiers[tier]
            return {**mod, "flashcards": _ensure_six_plus_flashcards(skill, tier, mod["flashcards"])}

    # 2. Skill-adaptive environment modules (Java, DataViz matplotlib/seaborn, Git/GitHub, SQL, Non-Coding, JS)
    if env in ("java", "python_dataviz", "git", "sql", "non_coding", "javascript"):
        mod = build_env_module(skill, tier, current, target, env)
        if mod:
            if tier == "Introduction":
                intro_block = ConceptBlock(
                    title=f"0. Introduction to {skill} (Starting from {current}%)",
                    explanation=(
                        f"Starting {skill} from {current}% toward {target}%: master core concepts below"
                        + (" (no coding test required)." if env == "non_coding" else f" in the {env} workspace.")
                    ),
                    code_example=mod["concepts"][0].code_example if mod["concepts"] else "",
                )
                mod["concepts"] = [intro_block, *mod["concepts"]]
            mod["flashcards"] = _ensure_six_plus_flashcards(skill, tier, mod["flashcards"])
            return mod

    # 3. Remaining curated Python architecture skills (Async Concurrency, Kafka)
    if tier == "Introduction":
        return _introduction_module(skill, target)

    # 2. Curated base skill enriched with level header
    if skill in BASE_CURATED_SKILLS:
        mod = BASE_CURRICULUM_WITH_LEVEL(BASE_CURATED_SKILLS[skill], skill, tier, current, target)
        mod["flashcards"] = _ensure_six_plus_flashcards(skill, tier, mod["flashcards"])
        return mod
    for key, base in BASE_CURATED_SKILLS.items():
        if key.lower() in skill.lower() or skill.lower() in key.lower():
            mod = BASE_CURRICULUM_WITH_LEVEL(base, skill, tier, current, target)
            mod["flashcards"] = _ensure_six_plus_flashcards(skill, tier, mod["flashcards"])
            return mod

    # 3. Dynamic level-adapted module for any other skill
    mod = _level_adapted_generic_module(skill, tier, current, target)
    mod["flashcards"] = _ensure_six_plus_flashcards(skill, tier, mod["flashcards"])
    return mod


def BASE_CURRICULUM_WITH_LEVEL(base: dict, skill: str, tier: LevelTier, current: int, target: int) -> dict:
    intro = ConceptBlock(
        title=f"0. Tailored Focus for {tier} Level ({current}% -> {target}%)",
        explanation=(
            f"Since you are currently at {tier} level ({current}%) for {skill}, "
            + (
                "start by mastering the core filter/validation flow and common failure guards below."
                if tier == "Beginner"
                else "focus on tightening edge-case handling, error isolation, and production invariants."
                if tier == "Intermediate"
                else "focus on security hardening, concurrency boundaries, and zero-trust validation at scale."
            )
        ),
        code_example="",
    )
    return {
        "concepts": [intro, *base["concepts"]],
        "pitfalls": list(base["pitfalls"]),
        "flashcards": [fc.model_copy() for fc in base["flashcards"]],
        "kata": base["kata"].model_copy(),
    }


def _detect_module_track(focus_module: str | None) -> str:
    if not focus_module:
        return "general"
    low = focus_module.lower()
    if any(k in low for k in ["module 2", "lab", "kata", "hands-on", "exercise", "hardening"]):
        return "module2_lab"
    if any(k in low for k in ["rehearsal", "integration", "end-to-end", "final"]):
        return "rehearsal"
    if any(k in low for k in ["module 1", "intro", "architecture", "optimization", "pattern", "workflow"]):
        return "module1_theory"
    return "general"


def _module_lab_lessons(skill: str, tier: LevelTier, current: int, target: int) -> tuple[list[ConceptBlock], list[Flashcard]]:
    """Distinct hands-on lab & refactoring lessons for Module 2 so Module 1 and Module 2 never show identical content."""
    lessons = [
        ConceptBlock(
            title=f"Lab 1: Refactoring Fragile {skill} Code to Defensive Style",
            explanation=f"In Module 2, move from reading theory to fixing real defects. Spot missing type checks, unguarded loops, and raw exceptions in {skill}.",
            code_example=(
                "# Before (fragile):\n"
                "def total(items): return sum(i['price'] for i in items)\n\n"
                "# After (defensive):\n"
                "def total(items: list) -> float:\n"
                "    if not isinstance(items, list):\n"
                "        raise ValueError('items must be a list')\n"
                "    return round(sum(float(i.get('price', 0)) for i in items if isinstance(i, dict)), 2)"
            ),
        ),
        ConceptBlock(
            title=f"Lab 2: Writing Boundary Guards for {skill} Edge Cases",
            explanation="Practice handling empty arrays, None values, zero denominators, and negative thresholds before your core logic executes.",
            code_example="if not records:\n    return {'valid_count': 0, 'invalid_count': 0}\nif max_concurrency < 1:\n    raise ValueError('Must be >= 1')",
        ),
        ConceptBlock(
            title=f"Lab 3: Isolating Partial Failures Without Crashing",
            explanation="When processing a batch in production, wrap each individual record inside try/except so one bad item is counted and skipped cleanly.",
            code_example="for rec in records:\n    try:\n        apply_record(rec)\n    except (TypeError, ValueError):\n        rejected += 1",
        ),
        ConceptBlock(
            title=f"Lab 4: Eliminating Hidden O(n^2) Bottlenecks",
            explanation="Replace nested membership checks (`if x in list_a`) with O(1) hash sets (`seen = set()`) during coding drills.",
            code_example="seen = set()\nfor event_id in incoming:\n    if event_id in seen:\n        continue\n    seen.add(event_id)",
        ),
        ConceptBlock(
            title=f"Lab 5: Enforcing Predictable Return Shapes for Tests",
            explanation="Automated test harnesses and API consumers depend on consistent dictionary keys and exact types.",
            code_example="return {'applied': applied, 'skipped': skipped, 'rejected': rejected}",
        ),
        ConceptBlock(
            title=f"Lab 6: Avoiding Shared Mutable State Across Calls",
            explanation="Keep functions pure or return new copies so repeated test invocations never leak state into each other.",
            code_example="def add_entry(entries: list, item) -> list:\n    return [*entries, item]",
        ),
        ConceptBlock(
            title=f"Lab 7: Exception Propagation vs Recovery Drill",
            explanation="Know when to raise `ValueError` (invalid caller contract, e.g., negative limit) vs recover locally (malformed item inside batch).",
            code_example="if not isinstance(payload, dict):\n    raise ValueError('Invalid contract')",
        ),
        ConceptBlock(
            title=f"Lab 8: Self-Testing with Edge-Case Assertions ({tier})",
            explanation=f"Before clicking Submit at {current}% -> {target}%, always verify empty input, invalid type, and boundary error cases.",
            code_example="assert fn([]) == expected_empty\n# Also test invalid input raises ValueError",
        ),
    ]
    cards = [
        _fc("lab", 1, f"[Lab] When should a {skill} function raise ValueError instead of skipping?", "When the top-level caller contract itself is invalid (e.g., `records` is None or `max_concurrency < 1`).", "Core"),
        _fc("lab", 2, f"[Lab] When should {skill} isolate and count an error instead of crashing?", "When processing a batch where one malformed item shouldn't abort valid sibling items.", "Deep Dive"),
        _fc("lab", 3, "[Lab] How do you fix an O(n^2) duplicate check inside a loop?", "Track seen IDs in a `set` or `dict` for O(1) average lookup.", "Core"),
        _fc("lab", 4, "[Lab] Why return `[...items, newItem]` instead of `items.push(newItem)`?", "Avoiding in-place mutation prevents subtle bugs in React state and reusable helpers.", "Core"),
        _fc("lab", 5, "[Lab] What 3 test cases should you run before submitting any kata?", "1) Happy path, 2) Empty collection `[]`, 3) Invalid input raising `ValueError`.", "Edge Case"),
        _fc("lab", 6, "[Lab] Why keep helper functions small with early returns?", "Shallow nesting lowers cyclomatic complexity and makes edge cases obvious.", "Core"),
    ]
    return lessons, cards


def _ensure_eight_to_ten_tutor_lessons(
    skill: str, tier: LevelTier, current: int, target: int, concepts: list[ConceptBlock], env: str = "python"
) -> list[ConceptBlock]:
    """Ensure the AI Tutor delivers 8-10 structured, progressive lessons tailored to the skill environment."""
    result = [c.model_copy() for c in concepts]
    seen_titles = {c.title.strip().lower() for c in result}

    for env_block in env_tutor_lessons(skill, tier, current, target, env):
        if len(result) >= 9:
            break
        if env_block.title.strip().lower() not in seen_titles:
            seen_titles.add(env_block.title.strip().lower())
            result.append(env_block)

    if env in ("java", "git", "sql", "non_coding", "python_dataviz", "javascript"):
        supplement_templates = [
            ConceptBlock(
                title=f"Practice Strategy 1: Common Boundary Failures in {skill}",
                explanation=f"Always test empty inputs, unexpected types, and edge conditions before submitting in {skill}.",
                code_example="",
            ),
            ConceptBlock(
                title=f"Practice Strategy 2: Trade-offs & Root-Cause Analysis in {skill}",
                explanation=f"Explain why you chose your approach, what could fail at scale, and how to validate correctness.",
                code_example="",
            ),
            ConceptBlock(
                title=f"Practice Strategy 3: Checklist Before Assessment ({tier})",
                explanation=f"Verify all edge cases for {skill} at {current}% -> {target}% and articulate clear, structured reasoning.",
                code_example="",
            ),
            ConceptBlock(
                title=f"Practice Strategy 4: Production Reliability in {skill}",
                explanation=f"Ensure predictable behavior, clear error reporting, and repeatable verification.",
                code_example="",
            ),
            ConceptBlock(
                title=f"Practice Strategy 5: Self-Review Rubric for {skill}",
                explanation=f"Review edge cases, failure isolation, and clarity before submitting your final response.",
                code_example="",
            ),
        ]
        for blk in supplement_templates:
            if len(result) >= 8:
                break
            if blk.title.strip().lower() not in seen_titles:
                seen_titles.add(blk.title.strip().lower())
                result.append(blk)
        return result

    if tier == "Introduction":
        extras = [
            ConceptBlock(
                title=f"Lesson: Variables & Data Types in {skill}",
                explanation=f"At {current}%, start by learning how {skill} stores text, numbers, booleans, and collections cleanly before manipulating them.",
                code_example="user_name: str = 'Alex'\nmax_retries: int = 3\nis_ready: bool = True",
            ),
            ConceptBlock(
                title=f"Lesson: Writing Small Single-Purpose Functions",
                explanation="Break problems into small functions that take explicit inputs, validate them, and return a clear result.",
                code_example="def is_valid_score(score: int) -> bool:\n    return isinstance(score, int) and 0 <= score <= 100",
            ),
            ConceptBlock(
                title=f"Lesson: Looping Safely Over Collections",
                explanation="Iterate over lists and dictionaries safely without modifying the collection while looping over it.",
                code_example="passed = []\nfor s in scores:\n    if s >= 85:\n        passed.append(s)",
            ),
            ConceptBlock(
                title=f"Lesson: Handling Empty & None Edge Cases",
                explanation="Always guard against empty lists `[]`, empty strings `''`, and `None` at the very top of your function.",
                code_example="if not records:\n    return {'count': 0, 'items': []}",
            ),
            ConceptBlock(
                title=f"Lesson: Catching Invalid Data with try/except",
                explanation="External inputs are messy. Wrap conversions in try/except so one bad item doesn't crash the whole run.",
                code_example="try:\n    val = float(raw)\nexcept (TypeError, ValueError):\n    val = 0.0",
            ),
            ConceptBlock(
                title=f"Lesson: Writing Your First Self-Check Assertions",
                explanation="Test both a normal input and an invalid/empty input using `assert` right after writing your function.",
                code_example="assert is_valid_score(90) is True\nassert is_valid_score(-5) is False",
            ),
        ]
    elif tier == "Beginner":
        extras = [
            ConceptBlock(
                title=f"Lesson: Defensive Input Validation in {skill}",
                explanation=f"Moving from {current}% toward {target}% requires guarding function boundaries with explicit type and range checks.",
                code_example="if not isinstance(payload, dict):\n    raise ValueError('Expected dictionary payload')",
            ),
            ConceptBlock(
                title=f"Lesson: Separating Validation from Business Logic",
                explanation="Keep input parsing separate from calculations so each helper stays short, readable, and easy to unit test.",
                code_example="def normalize(item):\n    return float(item['amount'])\n\ndef total(items):\n    return sum(normalize(i) for i in items)",
            ),
            ConceptBlock(
                title=f"Lesson: Avoiding Shared Mutable State Bugs",
                explanation="Never use mutable default arguments or mutate caller lists/dicts silently—return fresh copies instead.",
                code_example="def append_tag(tag: str, tags: list | None = None) -> list:\n    base = list(tags or [])\n    return [*base, tag]",
            ),
            ConceptBlock(
                title=f"Lesson: Designing Predictable Return Contracts",
                explanation="Return consistent dictionaries or typed objects with explicit status/count fields instead of mixing None and tuples.",
                code_example="return {'ok': True, 'valid_count': valid, 'invalid_count': invalid}",
            ),
            ConceptBlock(
                title=f"Lesson: Logging & Raising Meaningful Errors",
                explanation="Raise specific exceptions (`ValueError`, `KeyError`) with clear context messages instead of returning magic numbers like -1.",
                code_example="if limit < 1:\n    raise ValueError(f'limit must be >= 1, got {limit}')",
            ),
            ConceptBlock(
                title=f"Lesson: Boundary Testing Checklist for {skill}",
                explanation="Before finishing any coding interview question, check: empty input, wrong type, zero/negative numbers, and duplicate keys.",
                code_example="assert handler([]) == {'valid_count': 0, 'invalid_count': 0}",
            ),
        ]
    elif tier == "Intermediate":
        extras = [
            ConceptBlock(
                title=f"Lesson: Error Isolation in Batch Processing ({skill})",
                explanation=f"At {current}%, interviewers expect partial failures in a batch not to crash valid sibling items.",
                code_example="results = []\nfor item in batch:\n    try:\n        results.append({'ok': True, 'data': process(item)})\n    except ValueError as err:\n        results.append({'ok': False, 'error': str(err)})",
            ),
            ConceptBlock(
                title=f"Lesson: Idempotency & Duplicate Prevention",
                explanation="Network retries happen. Use unique request/event IDs so processing the same payload twice produces the exact same state.",
                code_example="if event_id in seen_ids:\n    return {'status': 'duplicate_skipped'}\nseen_ids.add(event_id)",
            ),
            ConceptBlock(
                title=f"Lesson: Bounded Resource & Concurrency Control",
                explanation="Always cap queue sizes, cache capacity, or concurrent workers so spikes don't exhaust memory or DB connections.",
                code_example="sem = asyncio.Semaphore(max_concurrency)\nasync with sem:\n    await call_downstream()",
            ),
            ConceptBlock(
                title=f"Lesson: Timeouts & Graceful Fallback",
                explanation="Never wait forever on external I/O. Attach explicit timeouts and return clean fallback errors when dependencies stall.",
                code_example="result = await asyncio.wait_for(fetch_data(), timeout=3.0)",
            ),
            ConceptBlock(
                title=f"Lesson: Clean Decomposition & Shallow Nesting",
                explanation="Use early `return` / `continue` guard clauses to keep nesting shallow and readable under code review.",
                code_example="if not record.get('id'):\n    rejected += 1\n    continue",
            ),
            ConceptBlock(
                title=f"Lesson: Performance Complexity Awareness",
                explanation="Prefer O(1) dict/set lookups over O(n) list scans inside loops—converting O(n^2) checks into O(n).",
                code_example="seen = set(existing_ids)  # O(1) membership checks",
            ),
        ]
    else:
        extras = [
            ConceptBlock(
                title=f"Lesson: High-Scale Architecture & Backpressure in {skill}",
                explanation=f"At Advanced level ({current}%), focus on how {skill} behaves under 10x traffic spikes, backpressure, and partial network partitions.",
                code_example="# Cap in-flight work & fail fast instead of queueing infinitely\nif active_workers >= max_limit:\n    raise RuntimeError('Backpressure limit reached')",
            ),
            ConceptBlock(
                title=f"Lesson: Security Hardening & Zero-Trust Boundaries",
                explanation="Treat every boundary payload as untrusted: pin algorithms, validate issuers/claims, block unsafe constructs, and sanitize inputs.",
                code_example="if token['iss'] != EXPECTED_ISSUER or token['exp'] <= now_ts:\n    raise ValueError('Security boundary check failed')",
            ),
            ConceptBlock(
                title=f"Lesson: Memory Bounds, Eviction & Leak Prevention",
                explanation="Long-lived services crash from unbounded caches or unclosed streams. Pair LRU eviction (`OrderedDict`) with explicit TTLs.",
                code_example="if len(cache) > max_size:\n    cache.popitem(last=False)  # O(1) LRU eviction",
            ),
            ConceptBlock(
                title=f"Lesson: Concurrency Safety & Race-Condition Elimination",
                explanation="Avoid check-then-act races across threads or async coroutines by using atomic updates, locks, or optimistic versioning.",
                code_example="async with entity_lock:\n    apply_atomic_transition(entity)",
            ),
            ConceptBlock(
                title=f"Lesson: Observability, Latency & Failure Telemetry",
                explanation="Instrument clear metrics (success/skip/reject counts, latency, error reasons) so production incidents are diagnosed in seconds.",
                code_example="return {'applied': applied, 'skipped': skipped, 'rejected': rejected}",
            ),
            ConceptBlock(
                title=f"Lesson: Chaos Testing & Adversarial Edge Cases",
                explanation="Test with malformed types, negative bounds, clock skew, duplicate events, and injected worker exceptions.",
                code_example="# Verify isolated failure leaves healthy siblings intact",
            ),
        ]

    for block in extras:
        if len(result) >= 9:
            break
        if block.title.strip().lower() not in seen_titles:
            seen_titles.add(block.title.strip().lower())
            result.append(block)
    return result


async def generate_elai_capsule(req: ElaiPrepRequest) -> ElaiCapsule:
    associate = store.get_associate(req.associate_id)
    account = store.get_account(req.account_id)
    if not associate or not account:
        raise ValueError("Associate or Account not found. Ensure both exist first.")

    target_skill = req.target_skill
    if not target_skill:
        target_skill = associate.gaps[0].skill if associate.gaps else account.skill_rubric[0].skill

    env = detect_skill_environment(target_skill)
    module_track = _detect_module_track(req.focus_module)
    current_score, tier, target_score = _resolve_user_skill_level(associate, account, target_skill)
    module = _select_curriculum(target_skill, tier, current_score, target_score)

    if module_track == "module2_lab" and env == "python":
        lab_concepts, lab_cards = _module_lab_lessons(target_skill, tier, current_score, target_score)
        concepts = lab_concepts
        flashcards = lab_cards
    else:
        concepts = [c.model_copy() for c in module["concepts"]]
        flashcards = [fc.model_copy() for fc in module["flashcards"]]

    if req.focus_module:
        concepts.insert(
            0,
            ConceptBlock(
                title=f"Focused Module: {req.focus_module}",
                explanation=(
                    f"This study session focuses specifically on '{req.focus_module}' for {target_skill} "
                    f"at your {tier} proficiency ({current_score}% -> target {target_score}%)."
                ),
                code_example="",
            ),
        )
    key_pitfalls: list[str] = list(module["pitfalls"])
    kata: CodingKata = module["kata"].model_copy()

    # Optional live LLM Tutor enrichment: 9-10 unique lessons + examples + 6+ flashcards tailored to exact module
    llm_payload = await llm_client.complete_json(
        system_prompt=(
            "You are a patient, expert 1-on-1 AI Technical Tutor teaching an employee based on their exact skill percentage and selected module. "
            "If proficiency is 0% (Introduction), teach from absolute scratch. "
            "If 75%+ (Advanced), teach deep architecture, internals, concurrency, security, performance, and production edge cases. "
            "IMPORTANT: Tailor ALL lessons specifically to the requested module topic so Module 1, Module 2, and other modules have completely distinct content and examples. "
            "Return JSON with keys:\n"
            "- concepts: list of 9 to 10 progressive tutor lessons, each {title, explanation, code_example} with rich explanation and concrete code example\n"
            "- key_pitfalls: list of 4 common mistakes\n"
            "- flashcards: list of 6 to 8 objects {front, back, difficulty} where difficulty is 'Core', 'Deep Dive', or 'Edge Case'."
        ),
        user_prompt=(
            f"Skill to teach: {target_skill} (Environment: {env}). "
            + ("Use Java code examples. " if env == "java" else "")
            + ("Use Python matplotlib.pyplot and seaborn code examples. " if env == "python_dataviz" else "")
            + ("Use Git/GitHub CLI command examples. " if env == "git" else "")
            + ("Use SQL query examples. " if env == "sql" else "")
            + ("This is a non-coding skill: leave code_example empty and focus on scenario frameworks. " if env == "non_coding" else "")
            + (f"Specific Module to teach right now: {req.focus_module}. " if req.focus_module else "")
            + f"Employee proficiency: {current_score}% ({tier} level) toward target {target_score}%. "
            f"Target role: {account.account_name}. Employee background: {associate.resume_summary}."
        ),
        temperature=0.45,
    )
    generation_source = "local"
    if llm_payload:
        generation_source = llm_client.last_source
        if isinstance(llm_payload.get("concepts"), list) and llm_payload["concepts"]:
            parsed_concepts = []
            for item in llm_payload["concepts"][:12]:
                if isinstance(item, dict) and item.get("title") and item.get("explanation"):
                    parsed_concepts.append(
                        ConceptBlock(
                            title=str(item["title"]),
                            explanation=str(item["explanation"]),
                            code_example=str(item.get("code_example", "")),
                        )
                    )
            if parsed_concepts:
                concepts = parsed_concepts
        if isinstance(llm_payload.get("key_pitfalls"), list) and llm_payload["key_pitfalls"]:
            key_pitfalls = [str(x) for x in llm_payload["key_pitfalls"][:5]]
        if isinstance(llm_payload.get("flashcards"), list) and llm_payload["flashcards"]:
            parsed_fc = []
            for idx, item in enumerate(llm_payload["flashcards"][:10]):
                if isinstance(item, dict) and item.get("front") and item.get("back"):
                    diff = item.get("difficulty", "Core")
                    if diff not in ("Core", "Deep Dive", "Edge Case"):
                        diff = "Core"
                    parsed_fc.append(
                        Flashcard(
                            id=f"fc-llm-{idx}-{uuid.uuid4().hex[:4]}",
                            front=str(item["front"]),
                            back=str(item["back"]),
                            difficulty=diff,
                        )
                    )
            if parsed_fc:
                flashcards = _ensure_six_plus_flashcards(target_skill, tier, parsed_fc)

    if len(concepts) < 8:
        concepts = _ensure_eight_to_ten_tutor_lessons(target_skill, tier, current_score, target_score, concepts, env=env)
    flashcards = _ensure_six_plus_flashcards(target_skill, tier, flashcards)

    summary_notes = "\n\n".join(f"### {c.title}\n{c.explanation}" for c in concepts)

    capsule = ElaiCapsule(
        capsule_id=f"cap-{uuid.uuid4().hex[:6]}",
        associate_id=req.associate_id,
        account_id=req.account_id,
        target_skill=target_skill,
        focus_module=req.focus_module,
        user_level_score=current_score,
        user_level_label=tier,
        target_level_score=target_score,
        generation_source=generation_source,
        concepts=concepts,
        summary_notes=summary_notes,
        key_pitfalls=key_pitfalls,
        flashcards=flashcards,
        coding_kata=kata,
    )
    store.save_capsule(capsule)
    return capsule
