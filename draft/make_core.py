"""Fill test vectors and references into the core draft source.

    python3 draft/make_core.py
"""
import argparse
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--revision", choices=("07", "08", "09"), default="08")
revision = parser.parse_args().revision
stem = "draft-kapiyoldas-prp-" + revision


def rfc(number, title, authors, month, year):
    directory = "rfc" if revision == "07" else "info"
    people = "".join(f'<author initials="{i}" surname="{s}"/>' for i, s in authors)
    return (f'<reference anchor="RFC{number}" target="https://www.rfc-editor.org/{directory}/rfc{number}">'
            f'<front><title>{title}</title>{people}<date month="{month}" year="{year}"/></front>'
            f'<seriesInfo name="RFC" value="{number}"/></reference>')


def wrap(value):
    return "\n".join(value[i:i + 64] for i in range(0, len(value), 64))


spec = importlib.util.spec_from_file_location("vectors", os.path.join(HERE, "vectors.py"))
vectors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vectors)
hello, public, lsp = vectors.vectors()

normative = [
    rfc(2104, "HMAC: Keyed-Hashing for Message Authentication", [("H.", "Krawczyk"), ("M.", "Bellare"), ("R.", "Canetti")], "February", 1997),
    rfc(2119, "Key words for use in RFCs to Indicate Requirement Levels", [("S.", "Bradner")], "March", 1997),
    rfc(6234, "US Secure Hash Algorithms (SHA and SHA-based HMAC and HKDF)", [("D.", "Eastlake"), ("T.", "Hansen")], "May", 2011),
    rfc(8032, "Edwards-Curve Digital Signature Algorithm (EdDSA)", [("S.", "Josefsson"), ("I.", "Liusvaara")], "January", 2017),
    rfc(8174, "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", [("B.", "Leiba")], "May", 2017),
]
informative = [
    rfc(2154, "OSPF with Digital Signatures", [("S.", "Murphy"), ("M.", "Badger"), ("B.", "Wellington")], "June", 1997),
    rfc(2474, "Definition of the Differentiated Services Field (DS Field) in the IPv4 and IPv6 Headers", [("K.", "Nichols"), ("S.", "Blake"), ("F.", "Baker"), ("D.", "Black")], "December", 1998),
    *([rfc(5715, "A Framework for Loop-Free Convergence", [("M.", "Shand"), ("S.", "Bryant")], "January", 2010), rfc(8333, "Micro-loop Prevention by Introducing a Local Convergence Delay", [("S.", "Litkowski"), ("B.", "Decraene"), ("C.", "Filsfils"), ("P.", "Francois")], "March", 2018)] if revision != "07" else []),
    *([rfc(4655, "A Path Computation Element (PCE)-Based Architecture", [("A.", "Farrel"), ("J.-P.", "Vasseur"), ("J.", "Ash")], "August", 2006), rfc(6976, "Framework for Loop-Free Convergence Using the Ordered Forwarding Information Base (oFIB) Approach", [("M.", "Shand"), ("S.", "Bryant"), ("S.", "Previdi"), ("C.", "Filsfils"), ("P.", "Francois"), ("O.", "Bonaventure")], "July", 2013)] if revision == "09" else []),
    *([rfc(7911, "Advertisement of Multiple Paths in BGP", [("D.", "Walton"), ("A.", "Retana"), ("E.", "Chen"), ("J.", "Scudder")], "July", 2016)] if revision == "09" else []),
    rfc(5880, "Bidirectional Forwarding Detection (BFD)", [("D.", "Katz"), ("D.", "Ward")], "June", 2010),
    rfc(7471, "OSPF Traffic Engineering (TE) Metric Extensions", [("S.", "Giacalone"), ("D.", "Ward"), ("J.", "Drake"), ("A.", "Atlas"), ("S.", "Previdi")], "March", 2015),
    rfc(8570, "IS-IS Traffic Engineering (TE) Metric Extensions", [("L.", "Ginsberg"), ("S.", "Previdi"), ("S.", "Giacalone"), ("D.", "Ward"), ("J.", "Drake"), ("Q.", "Wu")], "March", 2019),
    rfc(8900, "IP Fragmentation Considered Fragile", [("R.", "Bonica"), ("F.", "Baker"), ("G.", "Huston"), ("R.", "Hinden"), ("O.", "Troan"), ("F.", "Gont")], "September", 2020),
    rfc(8966, "The Babel Routing Protocol", [("J.", "Chroboczek"), ("D.", "Schinazi")], "January", 2021),
    rfc(9350, "IGP Flexible Algorithm", [("P.", "Psenak"), ("S.", "Hegde"), ("C.", "Filsfils"), ("K.", "Talaulikar"), ("A.", "Gulko")], "February", 2023),
    rfc(2328, "OSPF Version 2", [("J.", "Moy")], "April", 1998),
    rfc(3552, "Guidelines for Writing RFC Text on Security Considerations", [("E.", "Rescorla"), ("B.", "Korver")], "July", 2003),
    rfc(4271, "A Border Gateway Protocol 4 (BGP-4)", [("Y.", "Rekhter"), ("T.", "Li"), ("S.", "Hares")], "January", 2006),
    rfc(5286, "Basic Specification for IP Fast Reroute: Loop-Free Alternates", [("A.", "Atlas"), ("A.", "Zinin")], "September", 2008),
    rfc(6811, "BGP Prefix Origin Validation", [("P.", "Mohapatra"), ("J.", "Scudder"), ("D.", "Ward"), ("R.", "Bush"), ("R.", "Austein")], "January", 2013),
    rfc(7942, "Improving Awareness of Running Code: The Implementation Status Section", [("Y.", "Sheffer"), ("A.", "Farrel")], "July", 2016),
    rfc(8085, "UDP Usage Guidelines", [("L.", "Eggert"), ("G.", "Fairhurst"), ("G.", "Shepherd")], "March", 2017),
    rfc(9234, "Route Leak Prevention and Detection Using Roles in UPDATE and OPEN Messages", [("A.", "Azimov"), ("E.", "Bogomazov"), ("R.", "Bush"), ("K.", "Patel"), ("K.", "Sriram")], "May", 2022),
]
with open(os.path.join(HERE, stem + ".src"), encoding="utf-8") as f:
    text = f.read()
for key, value in (("@HELLO@", wrap(hello)), ("@PUBLIC@", wrap(public)), ("@LSP@", wrap(lsp)),
                   ("@NORMATIVE@", "\n".join(normative)), ("@INFORMATIVE@", "\n".join(informative))):
    text = text.replace(key, value)
with open(os.path.join(HERE, stem + ".xml"), "w", encoding="utf-8") as f:
    f.write(text)
