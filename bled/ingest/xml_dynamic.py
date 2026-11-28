"""Emit standalone Ruby and PHP for the unnamespaced XML selection profiles."""
import re


KINDS = ("nodes", "first-text")
TARGETS = ("ruby", "php")


def emit(plan, target):
    if plan.kind not in KINDS or target not in TARGETS:
        return None
    root, child, field, op, n = (plan.args[key] for key in ("root", "child", "field", "op", "n"))
    if (not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", name) for name in (root, child, field))
            or op not in (">", ">=") or type(n) is not int or not 0 <= n < 10**9):
        raise ValueError("outside the XML selector profile")
    first = plan.kind == "first-text"
    if target == "ruby":
        result = "values.fetch(0, '')" if first else "values"
        return f"""require 'rexml/document'
require 'rexml/xpath'

def observe(xml)
  raise ArgumentError, 'expected XML without a DTD' if xml.include?('<!DOCTYPE') || xml.include?("\\0")
  parent = REXML::Document.new(xml).root
  values = []
  if parent && parent.namespace.empty? && parent.name == '{root}'
    parent.each_element do |node|
      next unless node.namespace.empty? && node.name == '{child}'
      amount = node.attributes.to_a.find {{ |attr| attr.expanded_name == '{field}' }}
      next unless amount
      if Integer(amount.value, 10) {op} {n}
        values << REXML::XPath.match(node, './/text()').map(&:value).join
      end
    end
  end
  {result}
end
"""
    result = "($values[0] ?? '')" if first else "$values"
    return f"""<?php
function observe(string $xml): {'string' if first else 'array'} {{
    if (str_contains($xml, '<!DOCTYPE') || str_contains($xml, "\\0")) {{
        throw new InvalidArgumentException('expected XML without a DTD');
    }}
    $document = new DOMDocument();
    if (!$document->loadXML($xml, LIBXML_NONET)) {{
        throw new InvalidArgumentException('invalid XML document');
    }}
    $values = [];
    $path = new DOMXPath($document);
    foreach ($path->query('/{root}/{child}') as $node) {{
        if (!$node->hasAttribute('{field}')) continue;
        $amount = trim($node->getAttribute('{field}'));
        if (!preg_match('/^[+-]?[0-9]+$/D', $amount)) {{
            throw new InvalidArgumentException('expected a decimal integer');
        }}
        if ((int)$amount {op} {n}) {{
            $values[] = $node->textContent;
        }}
    }}
    return {result};
}}
"""
