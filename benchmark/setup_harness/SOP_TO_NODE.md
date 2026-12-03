The scheduling entry point accepts reviewed nodes. For an example of the upstream handoff, consider a packaging SOP reading “Verify the label against the order. Pack the item in the labeled box.” Give an LLM this instruction:

“Draft one node per distinct action. For each node return the source sentence, object, action, typed inputs and outputs, predecessor IDs and unresolved questions. Preserve the original order. Leave duration, worker time and overnight eligibility unset unless reviewed. Return JSON and flag any ambiguous material identity.”

A plausible first draft links verify_label (order + label → verified_label) to pack_item (item + box + verified_label → packed_item). A worker confirms whether the box is already labeled and whether the first step identifies that specific box. The planner needs reviewed timing and checkpoint fields before scheduling. This example illustrates the input contract; no extraction accuracy was measured.

[Inspect the example draft JSON](draft_nodes.json).
