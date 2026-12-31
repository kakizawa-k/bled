# Locate the source of a dependency flag

[日本語](graph.ja.md) · [Overview](../README.md) · [Inspect operations](review.md)

For graphs of functions or files, assign a number to each vertex starting at zero. Create `index.json` with the following contents.

```json
{"requires":[[1],[0,2],[],[0]],"flags":[1,2,4,8]}
```

The fourth row of `requires` says vertex 3 depends on vertex 0. Use `flags` for findings at the vertex itself. Allocate one bit to each type of finding and add the corresponding values. Paths in a graph of possible calls are themselves possible paths.

```text
bledc graph --indexed index.json
bledc graph --indexed index.json --from 3 --to 2
bledc graph --indexed index.json --users 2 --to 3
bledc graph --indexed index.json --causes 31 --from 3
bledc graph --indexed index.json --causes 4 --out next.json
```

1. With no extra options the command reports strongly connected components, heights and flags inherited from dependencies. Vertices 0 and 1 form a cycle. The union of flags at 3 is 15.
2. `--from 3 --to 2` returns `[3,0,1,2]`. To walk toward callers use `--users 2 --to 3` and expect `[2,1,0,3]`. Omit `--to` for all reachable vertices.
3. `--causes 31 --from 3` gives a shortest path from 3 to a source of each selected bit (1, 2, 4, 8 and 16). The path for 4 is `[3,0,1,2]`. The path for 8 is `[3]`. The path for 16 is `[]` because it is absent. This option walks toward dependencies and excludes `--users` and `--to`.
4. `--causes 4` returns a `next` array equal to `[1,2,2,0]`. Self means the source has been reached and -1 means there is no path. `direct` counts the sources, `reachable` counts all vertices with a path including the sources and `max_distance` is the longest such shortest distance. It is zero if no vertex has the flag. Use `--out` to write a new file.

The [search](../src/graph_causes.bled) traverses reverse edges from all vertices carrying each flag. For equal-length paths the smallest source number wins and ascending adjacency order resolves remaining ties. Check the underlying definitions before deciding what to port.

The limits are 200,000 vertices and 1,048,576 edges. Each adjacency row must be strictly increasing. Flags can range from zero to 2,147,483,647. Select a positive mask. The number of selected bits times the vertex count may not exceed 1,048,576. The same product for edges is limited to 8,388,608.

## Read prerequisites before the selected root

Write an increasing list of unique IDs such as `[0,2,3]` to `roots.json`.

~~~text
bledc graph --indexed index.json --closure 2
bledc graph --indexed index.json --closures roots.json --out plan.json
bledc graph --indexed index.json --closures roots.json --compare plan.json
~~~

The command returns one entry per root in `results`. Each `order` lists distinct dependencies before their callers, ending with the root. The `flags` value includes every reachable vertex's flags. The `edges` value counts all outgoing edges within this set. The traversal uses depth-first postorder and visits neighbors by increasing ID.

In this example root 2 yields `[2]`. Root 3 reaches the cycle between 0 and 1. In that case `order` is empty, `cycle` shows `[0,1,0]` and `unordered` contains all four vertices. Only the first detected cycle is shown. To inspect all cyclic components, omit the traversal options.

Use either `--closure` or `--closures` on its own. Use `--out` to save a new JSON file or `--compare` to check the exact bytes of a saved report. Select 1 to 32,768 roots. Total visits including overlaps between roots are limited to 524,288 vertices and 2,097,152 edges. The report limit is 16 MiB. Inferred dependencies suggest a reading order. Type checks and porting decisions remain separate.
