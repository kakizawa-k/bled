"""Standalone Perl observations for bounded records and host inputs."""

from .record_dynamic import KINDS, _valid


def _body(kind, args):
    if kind == "outdated":
        key = args["prerequisite"]
        return ('my $built = $x->{"build"};\n'
                f'return !defined($built) || $built < $x->{{"{key}"}} ? JSON::PP::true : JSON::PP::false;')
    comparison = f"{args['op']} {args['n']}"
    if kind == "echo-if":
        return f'return $x {comparison} ? ["free"] : [];'
    if kind == "bindings":
        return ('my %seen;\nmy @selected;\n'
                'for my $triple (@$x) {\n'
                '    next if $seen{JSON::PP::encode_json($triple)}++;\n'
                '    my ($subject, $predicate, $amount) = @$triple;\n'
                f'    push @selected, $subject if $predicate eq "urn:amount" && $amount {comparison};\n'
                '}\nreturn [sort @selected];')
    if kind == "awk":
        return ('my @selected;\nfor my $line (@$x) {\n'
                '    my @fields = ($line =~ /[^ \\t]+/g);\n'
                f'    my $amount = $fields[{args["fieldno"] - 1}];\n'
                '    die "expected an integer field" unless defined($amount) && $amount =~ /\\A[+-]?[0-9]+\\z/;\n'
                f'    push @selected, $fields[{args["printno"] - 1}] if $amount {comparison};\n'
                '}\nreturn \\@selected;')
    rows = f'@{{$x->{{"{args["table"]}"}}}}' if kind == "select" else "@$x"
    field = args["field"] if kind == "select" else "amount"
    projection = args["projection"] if kind == "select" else "id"
    value = "$row" if kind == "filter-rows" else f'$row->{{"{projection}"}}'
    result = "\\@selected" if kind == "filter-rows" else "[sort @selected]"
    return (f'my @selected;\nfor my $row ({rows}) {{\n'
            f'    my $amount = $row->{{"{field}"}};\n'
            '    next unless defined($amount);\n'
            '    die "expected an integer amount" if ref($amount) || !(B::svref_2object(\\$amount)->FLAGS & B::SVf_IOK());\n'
            f'    push @selected, {value} if $amount {comparison};\n'
            f'}}\nreturn {result};')


def emit(plan, target):
    """Emit an observe function on native Perl scalar, array, or hash inputs."""
    kind, args = plan.kind, plan.args
    if target != "perl" or kind not in KINDS or not _valid(kind, args):
        return None
    imports = "use strict;\nuse warnings;\n"
    if kind in ("bindings", "outdated"):
        imports += "use JSON::PP ();\n"
    if kind in ("select", "graph-nodes", "filter-rows"):
        imports += "use B ();\n"
    body = "\n".join("    " + line for line in _body(kind, args).splitlines())
    return imports + f"\nsub observe {{\n    my ($x) = @_;\n{body}\n}}\n\n1;\n"
