"""Recognize an HTML order list rendered from externally supplied XML."""


TEMPLATE = """<!doctype html>
<ol id="matches" data-minimum="~"></ol>
<script>
function renderOrders(xml) {
  if (xml.includes("<!DOCTYPE")) throw new Error("expected XML without a DTD");
  const root = new DOMParser().parseFromString(xml, "application/xml").documentElement;
  const list = document.getElementById("matches");
  list.replaceChildren();
  if (root.namespaceURI !== null || root.localName !== "orders") return;
  for (const item of root.children) {
    if (item.namespaceURI !== null || item.localName !== "order") continue;
    const amount = item.getAttribute("amount");
    if (amount !== null && BigInt(amount) >= BigInt(list.dataset.minimum)) {
      const line = document.createElement("li");
      line.textContent = item.textContent;
      list.appendChild(line);
    }
  }
}
</script>
"""
TARGETS = ("html",)


def source(n):
    return TEMPLATE.replace("~", str(n))


def operands(language, tree):
    if language != "html":
        return None
    from .collection_profiles import _capture

    literal = _capture(language, "4711", source(4711), tree)
    if literal is None or len(literal) != 1 or literal not in "0123456789":
        return None
    return "nodes", {"root": "orders", "child": "order", "field": "amount", "op": ">=", "n": int(literal)}
