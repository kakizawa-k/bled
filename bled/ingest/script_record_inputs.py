"""Recognize complete native Lua, Ruby, and PHP record-list query fragments."""

import re


SOURCES = {
    "lua": (
        "local function string_before(left, right)\n"
        "    local common = math.min(#left, #right)\n"
        "    for index = 1, common do\n"
        "        local a, b = left:byte(index), right:byte(index)\n"
        "        if a ~= b then return a < b end\n"
        "    end\n"
        "    return #left < #right\n"
        "end\n"
        "return function(orders)\n"
        "    local ids = {}\n"
        "    for _, order in ipairs(orders) do\n"
        "        local amount = order.amount\n"
        '        if math.type(amount) == "integer" and amount >= @LIMIT@ then\n'
        "            table.insert(ids, order.id)\n"
        "        end\n"
        "    end\n"
        "    table.sort(ids, string_before)\n"
        '    return setmetatable(ids, {__name = "bled_sequence"})\n'
        "end\n"
    ),
    "ruby": (
        "def observe(orders)\n"
        "  ids = []\n"
        "  orders.each do |order|\n"
        '    amount = order["amount"]\n'
        "    if amount.is_a?(Integer) && amount >= @LIMIT@\n"
        '      ids << order.fetch("id")\n'
        "    end\n"
        "  end\n"
        "  ids.sort\n"
        "end\n"
    ),
    "php": (
        "<?php\n"
        "declare(strict_types=1);\n"
        "function observe(array $orders): array {\n"
        "    $ids = [];\n"
        "    foreach ($orders as $order) {\n"
        "        $amount = $order->amount ?? null;\n"
        "        if (is_int($amount) && $amount >= @LIMIT@) {\n"
        "            $ids[] = $order->id;\n"
        "        }\n"
        "    }\n"
        "    sort($ids, SORT_STRING);\n"
        "    return $ids;\n"
        "}\n"
    ),
}
TARGETS = tuple(SOURCES)
MAX_THRESHOLD = 2**31 - 1
MARKER = 4711


def source(language, threshold):
    """Return one native record query with the requested integer boundary."""
    if language not in SOURCES or type(threshold) is not int or not 0 <= threshold <= MAX_THRESHOLD:
        raise ValueError("expected a bounded native record-list query")
    return SOURCES[language].replace("@LIMIT@", str(threshold))


def operands(language, tree):
    """Capture the one variable threshold from the complete native program shape."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    digits = _capture(language, str(MARKER), source(language, MARKER), tree)
    if digits is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", digits):
        return None
    n = int(digits)
    return ("graph-nodes", {"op": ">=", "n": n}) if n <= MAX_THRESHOLD else None
