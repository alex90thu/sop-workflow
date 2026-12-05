"""A small controlled-English semantic splitter for a packaging example."""
import argparse
import json
import re


def draft(text):
    # Restrict the grammar so an unsupported instruction cannot silently disappear.
    match = re.fullmatch(
        r"Inspect the (?P<object>[a-z]+(?: [a-z]+)*) and (?P<action>seal|label) it\.",
        text, flags=re.I
    )
    if match is None:
        raise ValueError("Expected 'Inspect the <object> and seal/label it.'")
    item = match["object"].lower()
    action = match["action"].lower()
    separator = text.lower().rindex(" and ")
    spans = [[0, separator], [separator + 5, len(text) - 1]]
    states = [item, f"inspected {item}", f"{'sealed' if action == 'seal' else 'labeled'} {item}"]
    nodes = []
    for i, verb in enumerate(["inspect", action]):
        nodes.append(dict(id=f"n{i+1}", action=verb, object=item,
                          source_span=spans[i], input_type=states[i],
                          output_type=states[i+1], labor_min=None,
                          equipment_min=None, overnight_after=None))
    return dict(source=text, status="pending_review", nodes=nodes,
                edges=[{"from":"n1.output","to":"n2.input"}])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sentence", nargs="?", default="Inspect the carton and seal it.")
    print(json.dumps(draft(parser.parse_args().sentence), indent=2))
