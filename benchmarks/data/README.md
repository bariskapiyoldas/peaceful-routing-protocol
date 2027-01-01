# Historical network graphs

Source: [Internet Topology Zoo](https://github.com/mroughan/InternetTopologyZoo/tree/51118849b99534f01010d885d66321433a7eef9e/graphml), Simon Knight, Hung X. Nguyen, Nickolas Falkner, Rhys Bowden and Matthew Roughan. See [dataset DOI](https://doi.org/10.25909/30153949) and [paper](https://doi.org/10.1109/JSAC.2011.111002).

The derived CSV data in this directory are attributed under the source [CC BY 4.0 license](https://github.com/mroughan/InternetTopologyZoo/blob/51118849b99534f01010d885d66321433a7eef9e/LICENSE). The repository software license applies separately.

Both maps are dated August 2010. The [converter](../convert_zoo.py) retains connectivity, assigns consecutive IDs from 1 in numeric order, discards attributes and self-links, and collapses parallel edges into undirected links. This is a modified dataset. No endorsement by the operators or authors is implied.

| Source | Nodes | Original edges | Derived edges |
| --- | ---: | ---: | ---: |
| [Colt](https://github.com/mroughan/InternetTopologyZoo/blob/51118849b99534f01010d885d66321433a7eef9e/graphml/Colt.graphml) | 153 | 191 | 177 |
| [Cogentco](https://github.com/mroughan/InternetTopologyZoo/blob/51118849b99534f01010d885d66321433a7eef9e/graphml/Cogentco.graphml) | 197 | 245 | 243 |

With the two upstream files in the working directory, run:

```sh
python3 -m benchmarks.convert_zoo Colt.graphml | diff - benchmarks/data/colt-2010.csv
python3 -m benchmarks.convert_zoo Cogentco.graphml | diff - benchmarks/data/cogentco.csv
```
