## Takes in Stage 3 parser .json file. Uses 'pattern_mapping.json' for reference when looking for patterns.

## written for Blender 4.3
# - harpoonlobotomy

import json
import collections
from collections import defaultdict
from itertools import chain
import re

patterns = {}

def load_graph_links(json_data):
    links = []
    node_types = {}
    links_detailed = []

    for conn_id, conn in json_data.items():
        from_node = conn["From_Node"]
        to_node = conn["To_Node"]

        from_type = conn["From_Node_Type_Name"].split(" /")[0]
        to_type = conn["To_Node_Type_Name"].split(" /")[0]

        from_socket_id = conn["From_Socket"]
        to_socket_id = conn["To_Socket"]
        from_socket = conn["From_Socket_Name"]
        to_socket = conn["To_Socket_Name"]

        links.append((from_node, from_socket, to_node, to_socket))

        links_detailed.append((from_node, from_socket, from_socket_id, to_node, to_socket, to_socket_id))
        node_types[from_node] = from_type
        node_types[to_node] = to_type

    return links, node_types, links_detailed

def build_graph(links):
    forward_map = defaultdict(list)
    reverse_map = defaultdict(list)

    for from_node, from_sock, to_node, to_sock in links:
        forward_map[(from_node, from_sock)].append((to_node, to_sock))
        reverse_map[(to_node, to_sock)].append((from_node, from_sock))

    return forward_map, reverse_map


def remove_dead_ends(node_types, json_data):

    to_nodes = []
    from_nodes = []

    for conn in json_data.values():
        from_node = conn["From_Node"]
        to_node = conn["To_Node"]
        to_nodes.append(to_node)
        from_nodes.append(from_node)

    dead_ends = set()
    first_run = True
    counter = 0
    running = True
    material_node_id = None

    def loop_the_map_to_find_dead_ends(to_nodes, from_nodes, dead_ends, first_run, counter, material_node_id):
        # This bit could be improved upon so heavily. I'll rewrite it later.
        new_map = []
        for to_node in to_nodes:
            if first_run:
                nodetype = node_types.get(to_node)
                if 'material' in nodetype.lower():
                    material_node_id = to_node
                    counter += 1
                    return to_nodes, material_node_id
            else:
                if to_node not in from_nodes and to_node != material_node_id:
                    counter += 1
                    dead_ends.add(to_node)
                else:
                    
                    new_map.append(to_node)

        first_run = False
        if counter == 0:
            return new_map, False
        return new_map, counter

    counter_2 = 0
    still_running = None
    while running:
        if counter_2 == 0:
            _, material_node_id = loop_the_map_to_find_dead_ends(to_nodes, from_nodes, dead_ends, first_run, counter, material_node_id)
            counter_2 += 1
        else:
            first_run = False
            to_nodes, still_running = loop_the_map_to_find_dead_ends(to_nodes, from_nodes, dead_ends, first_run, counter, material_node_id)
            counter_2 += 1
            if not still_running:
                running = False
    return dead_ends


def extract_pattern_types(pattern_data_file, pattern):
    pattern_links = pattern_data_file[pattern]["Links"]
    pattern_nodes = set()
    pattern_node_types = {}
    for src, _, tgt, _ in pattern_links:
        for name in [src, tgt]:
            pattern_nodes.add(name)
            if name not in pattern_node_types:
                base = name.split("[")[0]
                pattern_node_types[name] = base

    return pattern_node_types, pattern_nodes

def build_candidate_pool(node_types, pattern_node_types, principle_node_type, principle_group):
    base_to_ids = defaultdict(set)
    for node_id, base_type in node_types.items():
        base_to_ids[base_type].add(node_id)
        if base_type == principle_node_type:
            principle_group.add(node_id)

    candidates = {}
    for pattern_node, base_type in pattern_node_types.items():
        candidates[pattern_node] = set(base_to_ids[base_type])

    return candidates

def apply_pattern_constraints(pattern_links, candidates, forward_map, reverse_map, principle_group):
    changed = True
    grouped_candidates = {}  # group_id -> role -> set(node_ids)
    node_id_to_group = {}    # node_id -> group_id
    deferred_group_propagation = defaultdict(list)

    while changed:
        changed = False

        for from_role, from_sock, to_role, to_sock in pattern_links:
            valid_from = set()
            valid_to = set()

            # FORWARD direction: from_role → to_role
            for from_node in candidates[from_role]:
                forward_targets = forward_map.get((from_node, from_sock), [])

                for to_node, actual_sock in forward_targets:
                    if to_node in candidates[to_role] and actual_sock == to_sock:
                        valid_from.add(from_node)
                        valid_to.add(to_node)

                        if from_node in principle_group:
                            node_id_to_group[from_node] = from_node

                        current_group = node_id_to_group.get(from_node)
                        if current_group:
                            if to_node not in node_id_to_group:
                                node_id_to_group[to_node] = current_group
                                changed = True
                            grouped_candidates.setdefault(current_group, {}).setdefault(from_role, set()).add(from_node)
                            grouped_candidates[current_group].setdefault(to_role, set()).add(to_node)
                        else:
                            deferred_group_propagation[from_node].append((to_node, to_role))

            # REVERSE direction: to_role → from_role
            for to_node in candidates[to_role]:
                reverse_sources = forward_map.get((from_node, from_sock), [])
                for (rev_target_node, rev_target_sock), reverse_sources in reverse_map.items():
                    if rev_target_node != to_node or rev_target_sock != to_sock:
                        continue
                    for source_node, actual_sock in reverse_sources:

                        if source_node in candidates[from_role] and actual_sock == from_sock:
                            valid_from.add(source_node)
                            valid_to.add(to_node)

                            if to_node in principle_group:
                                node_id_to_group[source_node] = to_node

                            current_group = node_id_to_group.get(to_node)

                            if current_group:
                                if from_node not in node_id_to_group:
                                    node_id_to_group[from_node] = current_group
                                    changed = True
                                grouped_candidates.setdefault(current_group, {}).setdefault(to_role, set()).add(to_node)
                                grouped_candidates[current_group].setdefault(from_role, set()).add(from_node)
                            else:
                                deferred_group_propagation[to_node].append((from_node, from_role))

            old_from = candidates[from_role]
            old_to = candidates[to_role]
            new_from = old_from & valid_from
            new_to = old_to & valid_to

            if new_from != old_from:
                candidates[from_role] = new_from
                changed = True

            if new_to != old_to:
                candidates[to_role] = new_to
                changed = True

            if not new_from or not new_to:
                return False

    new_deferred = defaultdict(list)
    for from_node, links in deferred_group_propagation.items():
        current_group = node_id_to_group.get(from_node)
        if current_group:
            for to_node, to_role in links:
                if to_node not in node_id_to_group:
                    node_id_to_group[to_node] = current_group
                    grouped_candidates.setdefault(current_group, {}).setdefault(to_role, set()).add(to_node)
                    changed = True
        else:
            new_deferred[from_node].extend(links)

    deferred_group_propagation = new_deferred

    return grouped_candidates

def propagate_groups_from_seed_nodes(candidates, pattern_links, forward_map, reverse_map, pattern_name, principle_group):
    node_to_group = {}
    exhausted = set()
    frontier = collections.deque()
    from_role = None
    from_socket = None
    to_node = None
    to_socket = None

    # Track potential roles per node and candidates per role
    node_to_roles = defaultdict(set)   # node_id -> set of possible roles (e.g. "LengthNode[1]")
    role_to_candidates = defaultdict(set)  # role -> set of node_ids that may be that role

    for role, node_ids in candidates.items():
        for node_id in node_ids:
            if node_id in principle_group:
                group_id = f"{node_id}/{pattern_name}"
                node_to_group[node_id] = group_id
                frontier.append((node_id, group_id))
                node_to_roles[node_id].add(role)
                role_to_candidates[role].add(node_id)

    while frontier:
        current_node, current_group = frontier.popleft()
        if current_node in exhausted:
            continue

        current_roles = node_to_roles.get(current_node, set())

        # Check each role pattern linked to this node's roles, to find connected nodes
        for role in current_roles:
            for from_role, from_socket, to_role, to_socket in pattern_links:
                if from_role != role:
                    continue

                forward_targets = forward_map.get((current_node, from_socket), [])
                for to_node, actual_to_socket in forward_targets:
                    if to_node in candidates[to_role] and actual_to_socket == to_socket:
                        if to_node == from_socket:
                            to_node = from_socket
                    else:
                        continue
                    if actual_to_socket != to_socket:
                        continue

                    # Assign group and roles
                    if to_node not in node_to_group:
                        node_to_group[to_node] = current_group
                        frontier.append((to_node, current_group))
                    if to_role not in node_to_roles[to_node]:
                        node_to_roles[to_node].add(to_role)
                        role_to_candidates[to_role].add(to_node)

            for from_role, from_socket, to_role, to_socket in pattern_links:
                if to_role != role:
                    continue

                reverse_sources = reverse_map.get((current_node, to_socket), [])
                for from_node, actual_from_socket in reverse_sources:
                    if from_node in candidates[from_role] and actual_from_socket == from_socket:
                        if to_node == from_socket:
                            to_node = from_socket
                    else:
                        continue
                    if from_node not in node_to_group:
                        node_to_group[from_node] = current_group
                        frontier.append((from_node, current_group))

                    if from_role not in node_to_roles[from_node]:
                        node_to_roles[from_node].add(from_role)
                        role_to_candidates[from_role].add(from_node)

        exhausted.add(current_node)

    return node_to_group, node_to_roles, role_to_candidates

def refine_candidates_by_socket_connectivity(node_to_group, node_to_roles, role_to_candidates, pattern_links, forward_map, reverse_map):

    new_node_to_roles = {node: set() for node in node_to_roles}
    new_role_to_candidates = {role: set() for role in role_to_candidates}

    # For each role, check each candidate node:
    for role, candidates in role_to_candidates.items():
        f_role, f_sock, t_role, t_sock = None, None, None, None
        related_links = [link for link in pattern_links if role == link[0] or role == link[2]]
        for node_id in candidates:
            matches_all = True

            for link in related_links:
                f_role, f_sock, t_role, t_sock = link

                if role == f_role:
                    targets = forward_map.get((node_id, f_sock), [])
                    if not any((target_node in role_to_candidates.get(t_role, set()) and actual_sock == t_sock)
                               for target_node, actual_sock in targets):
                        matches_all = False
                        break

                elif role == t_role:
                    sources = reverse_map.get((node_id, t_sock), [])
                    if not any((source_node in role_to_candidates.get(f_role, set()) and actual_sock == f_sock)
                               for source_node, actual_sock in sources):
                        matches_all = False
                        break

            if matches_all:
                new_role_to_candidates[role].add(node_id)
                new_node_to_roles.setdefault(node_id, set()).add(role)

    new_node_to_roles = {k: v for k, v in new_node_to_roles.items() if v}
    new_role_to_candidates = {k: v for k, v in new_role_to_candidates.items() if v}

    return node_to_group, new_node_to_roles, new_role_to_candidates

def find_external_connections(forward_map, reverse_map, matched_nodes, node_to_roles=None):
    start_nodes = set()
    end_nodes = set()
    contained_nodes = set()

    for (from_node, from_sock), targets in forward_map.items():
        for (to_node, to_sock) in targets:
            if to_node in matched_nodes and from_node not in matched_nodes:
                start_nodes.add(to_node)
            elif from_node in matched_nodes and to_node not in matched_nodes:
                end_nodes.add(from_node)

    contained_nodes = matched_nodes - start_nodes - end_nodes

    if node_to_roles:
        def attach_roles(nodes):
            return {
                str(node): next(iter(node_to_roles.get(node, {"Unknown"})))
                for node in sorted(nodes)
            }
        return attach_roles(start_nodes), attach_roles(end_nodes), attach_roles(contained_nodes)
    else:
        return sorted(start_nodes), sorted(end_nodes),  sorted(contained_nodes)

def build_grouped_candidates(node_to_group, node_to_roles, pattern_nodes):

    grouped_candidates = defaultdict(lambda: defaultdict(set))

    grouped_candidates_temp = defaultdict(lambda: defaultdict(set))
    test_number = len(pattern_nodes) - 1
    for node_id, group_id in node_to_group.items():
        roles = node_to_roles.get(node_id, set())

        for role in roles:
            grouped_candidates_temp[group_id][role].add(node_id)

    for group_id, role_map in grouped_candidates_temp.items():
        group = group_id
        role_uniqueness = set()
        if len(role_map) > test_number:
            for role, node_id in role_map.items():
                for id in node_id:
                    if id in role_uniqueness:
                        continue
                    else:
                        role_uniqueness.add(id)
                if id in role_uniqueness:
                    grouped_candidates[group][role].add(id)

        for role, nodes in role_map.items():
            role_map[role] = sorted(nodes)
    return dict(grouped_candidates)

def get_surgical_data(pattern_name, pattern_data, grouped_candidates, forward_map, links_detailed):

    all_links_for_current_pattern = {}

    trigger_lines = pattern_data.get("trigger_lines")
    pattern_amendments = {}
    for pattern in grouped_candidates.values():
        print()
        print(f" Starting surgical pattern for {pattern_name}.")
        
        for trigger_number in trigger_lines:
            add_node_dict = {}
            add_single_node = False
            added_node_name = startsock_out_id = endsock_in_id = None
            trigger_fromnode, trigger_fromsock, trigger_tonode, trigger_tosock = trigger_lines[trigger_number]
            trigger_type = pattern_data.get("updated_state").get(trigger_number + "_type")
            if trigger_type == "add_single_node":
                add_single_node = True
            else:
                add_single_node = False
            pattern_amendments[trigger_number] = {}
            pattern_dict = pattern_amendments[trigger_number][trigger_type] = {}
            current_trigger_links = pattern_data["updated_state"].get(trigger_number)
            print("    Trigger type: ", trigger_type)

            fromnode_id = next(iter(pattern.get(trigger_fromnode, [])), None)
            tonode_id = next(iter(pattern.get(trigger_tonode, [])), None)
            
            pattern_dict.update({
                "start_node": {
                    trigger_fromnode: fromnode_id},
                "start_sock": trigger_fromsock,
                "end_node": {
                    trigger_tonode: tonode_id},
                "end_sock": trigger_tosock
            })
            
            found_fromnode = any(lst[0] == trigger_fromnode for lst in current_trigger_links)
            found_tonode = any(lst[2] == trigger_tonode for lst in current_trigger_links)

            if not (found_fromnode or found_tonode):
                print(f"Pattern `{pattern_name} cannot complete: trigger fromnode and/or tonode not found in links. Returning.")
                return

            all_links_for_current_pattern[trigger_number + "_links"] = {}
            newlink = all_links_for_current_pattern[trigger_number + "_links"] = {}

            if trigger_type == "add_link":
                for i, link in enumerate(current_trigger_links):
                    start_sock = link[1]
                    end_sock = link[3]
                    pattern_dict.update({
                        "start_sock": {start_sock: "unknown"},
                        "end_sock": {end_sock: "unknown"}
                    })
                    newlink[i] = {
                        "from_node": fromnode_id,
                        "from_sock": start_sock + "___unknown",
                        "to_node": tonode_id,
                        "to_sock": end_sock + "___unknown"
                    }
                
            if trigger_type != "add_link":

                sock = value = values_test = None
                values_test = pattern_data.get("updated_state").get(trigger_number + "_default_values")
                if values_test:
                    default_values_nodes = pattern_data.get("updated_state").get(trigger_number + "_default_values").items()
                    for node in default_values_nodes:
                        node, sock_and_value = node
                        for sock, value in sock_and_value.items():
                            pattern_amendments.update({
                                trigger_number + "_default_values": {
                                    node: {sock: value}}})
                to_counter = 0
                from_counter = 0
                for i, link in enumerate(current_trigger_links):
                    if add_single_node:
                        if link[0] == trigger_fromnode:
                            if link[2] != trigger_tonode:
                                if not add_node_dict:
                                    add_node_dict = {}
                                _,_,added_node_name, added_to_sock = link
                                added_node_id = added_node_name + "_" + fromnode_id + "_" + str(i) + "_" + str(trigger_number),
                                added_to_sock_id = added_to_sock + "_" + trigger_fromsock + "_" + str(i) + "_" + str(trigger_number)
                                if to_counter != 0:
                                    add_node_dict.update({
                                        "added_to_sock_" + str(to_counter): added_to_sock,
                                        "added_to_sock_id_"  + str(to_counter): added_to_sock_id                                   
                                    })
                                else:
                                    add_node_dict.update({
                                        "added_node": added_node_name,
                                        "added_node_id": added_node_id[0],
                                        "added_to_sock": added_to_sock,
                                        "added_to_sock_id": added_to_sock_id
                                    })
                                to_counter += 1

                        if link[0] == added_node_name and added_node_name:
                            
                            added_from_sock = link[1]
                            added_from_sock_id = added_from_sock + "_" + trigger_tosock + "_" + str(i) + "_" + str(trigger_number)
                            if from_counter != 0:
                                add_node_dict.update({
                                        "added_from_sock_" + str(from_counter): added_from_sock,
                                        "added_from_sock_id_" + str(from_counter): added_from_sock_id
                                    })      
                            else:
                                add_node_dict.update({
                                    "added_from_sock": added_from_sock,
                                    "added_from_sock_id": added_from_sock_id
                                })
                            from_counter += 1

                for detailed_link in links_detailed:
                    if startsock_out_id and endsock_in_id:
                        pattern_dict.update({
                            "start_sock": {
                                trigger_fromsock: startsock_out_id
                            },
                            "end_sock": {
                                trigger_tosock: endsock_in_id
                            }})
                        break
                    
                    if len(detailed_link) != 6:
                        continue
                    out_node_id = out_socket = out_socket_id = in_node_id = in_socket = in_socket_id = None
                    if detailed_link[0] == fromnode_id or detailed_link[3] == tonode_id: ## think this is robust enough, maybe.
                        out_node_id, out_socket, out_socket_id, in_node_id, in_socket, in_socket_id = detailed_link
                        if out_node_id == fromnode_id and out_socket == trigger_fromsock:
                            startsock_out_id = out_socket_id
                        if in_node_id == tonode_id and in_socket == trigger_tosock:
                            endsock_in_id = in_socket_id


                for i, link in enumerate(current_trigger_links):
                    from_node, from_sock, to_node, to_sock = link
                    newlink[i] = {
                    }
                        
                    if from_node == trigger_fromnode:
                        newlink[i].update({"from_node": fromnode_id})
                        if from_sock == trigger_fromsock:
                            newlink[i].update({
                                "from_sock": next(iter(pattern_dict["start_sock"].values()))
                            })
                    else:
                        test = next(iter((grouped_candidates.values())))
                        for candidate, id in test.items():
                            if candidate == from_node:
                                id = next(iter(id))
                                newlink[i].update({"from_node": id})
                    
                    if to_node == trigger_tonode:
                        newlink[i].update({"to_node": tonode_id})
                        if to_sock == trigger_tosock:
                            newlink[i].update({
                                "to_sock": next(iter(pattern_dict["end_sock"].values()))
                            })
                    else:
                        test = next(iter((grouped_candidates.values())))
                        for candidate, id in test.items():
                            if candidate == to_node:
                                id = next(iter(id))
                                newlink[i].update({"to_node": id})

                    if len(newlink[i]) < 4:

                        dict1 = {"from_node": from_node, "from_sock": from_sock, "to_node": to_node, "to_sock": to_sock}
                        dict2 = newlink[i]
                        for k, v in dict1.items():
                            dict2.setdefault(k, v)
                        newlink[i] = dict2
                    
                    if add_single_node:
                        added_node_id = add_node_dict["added_node_id"]
                        fromnode = newlink[i].get("from_node")
                        fromsock = newlink[i].get("from_sock")
                        tonode = newlink[i].get("to_node")
                        tosock = newlink[i].get("to_sock")

                        if not fromsock.isdigit():
                            if not fromnode.isdigit():
                                added_fromsock = add_node_dict["added_from_sock_id"]
                                if fromnode in added_node_id:
                                    if fromsock in added_from_sock:
                                        newlink[i].update({
                                            "from_node": added_node_id,
                                            "from_sock": added_fromsock
                                        })
                                    else:
                                        if from_counter > 1:
                                            for idx in range(from_counter):
                                                if idx == 0:
                                                    continue
                                                test = add_node_dict.get("added_from_sock_id_" + str(idx))
                                                if tosock in test:
                                                    newlink[i].update({
                                                        "from_node": added_node_id,
                                                        "from_sock": test      
                                                    })                                
                        if not tosock.isdigit():
                            if not tonode.isdigit():
                                added_tosock = add_node_dict["added_to_sock_id"]
                                if tonode in added_node_id:
                                    if tosock in added_tosock:
                                        newlink[i].update({
                                            "to_node": added_node_id,
                                            "to_sock": added_tosock      
                                        })
                                    else:
                                        if to_counter > 1:
                                            for idx in range(to_counter):
                                                if idx == 0:
                                                    continue
                                                test = add_node_dict.get("added_to_sock_id_" + str(idx))
                                                if tosock in test:
                                                    newlink[i].update({
                                                        "to_node": added_node_id,
                                                        "to_sock": test      
                                                    })                        
                if add_single_node:
                    pattern_amendments.update({
                        str(trigger_number) + "_add_node": add_node_dict
                    })
                
                if "skip_node" == str(trigger_type):
                    end_node = pattern_dict["end_node"]
                    pattern_dict.update({
                        "node_to_skip": end_node})

    for index in all_links_for_current_pattern.values():
        for idx, link in index.items():

            def reorder_node_fields(link):
                desired_order = [
                    "from_node",
                    "from_sock",
                    "to_node",
                    "to_sock"
                ]

                from collections import OrderedDict
                ordered = OrderedDict()
                for key in desired_order:
                    if key in link:
                        ordered[key] = link[key]
                for key in link:
                    if key not in ordered:
                        ordered[key] = link[key]
                return ordered

        link = reorder_node_fields(link)
        index.update({idx: link})

    
    if all_links_for_current_pattern:
        pattern_amendments.update(all_links_for_current_pattern)

    return pattern_amendments

def build_ng_pattern_blocks_by_group(grouped_candidates, group_to_starts, group_to_ends, pattern_links, graph_links, links_detailed, principle_group):

    from collections import defaultdict
    name_to_input_socket = defaultdict(set)
    name_to_output_socket = defaultdict(set)

    name_to_input_socket_all = defaultdict(set)
    name_to_output_socket_all = defaultdict(set)

    id_to_input_socket_all = defaultdict(set)
    id_to_output_socket_all = defaultdict(set)

    id_to_input_name = defaultdict(set)
    id_to_output_name = defaultdict(set)

    for link in graph_links:
        if len(link) != 4:
            continue
        out_name, out_socket, in_name, in_socket = link
        name_to_output_socket_all[out_name].add(out_socket)
        name_to_input_socket_all[in_name].add(in_socket)

    for link in pattern_links:
        if len(link) != 4:
            continue
        out_name, out_socket, in_name, in_socket = link
        name_to_output_socket[out_name].add(out_socket)
        name_to_input_socket[in_name].add(in_socket)

    for detailed_link in links_detailed:
        if len(detailed_link) != 6:
            continue
        out_name, out_socket, out_socket_id, in_name, in_socket, in_socket_id = detailed_link
        id_to_input_socket_all[in_name].add(in_socket_id)
        id_to_output_socket_all[out_name].add(out_socket_id)

        id_to_input_name[in_socket_id].add(in_name)
        id_to_output_name[out_socket_id].add(out_name)

    ng_pattern_blocks = {}

    for group_id, role_to_nodes in grouped_candidates.items():
        group_node_ids = set(chain.from_iterable(role_to_nodes.values()))

        starts = group_to_starts.get(group_id, {})
        ends = group_to_ends.get(group_id, {})

        _, name_part = group_id.split("/", 1)

        group_data = {
            "Node_Id": group_id,
            "Node_Name": name_part,
            "Node_Type": name_part,
            "Is_NodeGroup": True,
            "Location": {"x": "0", "y": "0"},
            "m_Inputs": {"Connectors": []},
            "m_Outputs": {"Connectors": []}
        }

        # INPUTS
        for node_id, node_name in starts.items():
            if node_id not in group_node_ids:
                continue

            for detailed_link in links_detailed:
                out_name, out_socket, out_socket_id, in_name, in_socket, in_socket_id = detailed_link
                if in_name == node_id:
                    group_data["m_Inputs"]["Connectors"].append({
                        "Socket_Id": in_socket_id,
                        "Conn_Type": "z:Ref",
                        "Conn_Name": in_socket,
                        "Conn_name_2": node_name
                    })

                    group_data["m_Inputs"]["Connectors"] = interleave_connectors(group_data["m_Inputs"]["Connectors"])
                    group_data["m_Inputs"]["Connectors"].sort(key=lambda x: x["Conn_name_2"])

        # OUTPUTS
        for node_id, node_name in ends.items():
            if node_id not in group_node_ids:
                continue

            socket_names = name_to_output_socket_all.get(node_id, {""})
            socket_id = id_to_output_socket_all.get(node_id, {""})
            for socket in socket_names:
                for socket_id in socket_id:
                    group_data["m_Outputs"]["Connectors"].append({
                        "Socket_Id": socket_id,
                        "Conn_Type": "z:Ref",
                        "Conn_Name": socket,
                        "Conn_name_2": node_name
                    })

                group_data["m_Outputs"]["Connectors"] = interleave_connectors(group_data["m_Outputs"]["Connectors"])

        ng_pattern_blocks[group_id] = group_data

    return ng_pattern_blocks

def interleave_connectors(connector_list, name_key="Conn_name_2"):
    grouped = defaultdict(list)
    for conn in connector_list:
        match = re.match(r"([^\[]+)\[(\d+)\]", conn.get(name_key, ""))
        if match:
            prefix, index = match.groups()
            grouped[prefix].append((int(index), conn))
        else:
            grouped[""].append((0, conn))

    for prefix in grouped:
        grouped[prefix].sort(key=lambda x: (x[0], x[1]["Conn_Name"]))

        sorted_prefixes = sorted(grouped.keys())

    max_len = max(len(v) for v in grouped.values())
    interleaved = []
    for i in range(max_len):
        for prefix in sorted_prefixes:
            group = grouped[prefix]
            if i < len(group):
                interleaved.append(group[i][1])

    return interleaved

def export_to_json_pseudonode(output_path, combined_output):
    with open(output_path, 'w', encoding='utf-8') as f_out:
        json.dump(combined_output, f_out, indent=2)
    print(f"[Info] Wrote pattern sequence data to '{output_path}'")
    print("             __________________________________________________________________")
    print(" ")

# === MAIN DRIVER ===
def run(json_data_path, ng_blocks_out, pattern_data_file_path):

    try:
        with open(json_data_path) as f:
            json_data = json.load(f)

        with open(pattern_data_file_path) as f:
            pattern_data_file = json.load(f)
    except Exception as e:
        print(f"Failed to open JSON data or pattern file: {e}")
    print()
    print("[INFO] Building graph...")
    graph_links, node_types, links_detailed = load_graph_links(json_data)
    forward_map, reverse_map = build_graph(graph_links)
    dead_ends = remove_dead_ends(node_types, json_data)

    for pattern in pattern_data_file:
        if pattern == "dead_ends":
            pattern_type = pattern_name = pattern
        else:
            pattern_data = pattern_data_file[pattern]
            principle_node_type = pattern_data.get("principle_node_type")
            if not principle_node_type:
                principle_node_type = "CombineNode"
            pattern_name = pattern
            principle_group = set()

            pattern_links = pattern_data_file[pattern]["Links"]
            pattern_node_types, pattern_nodes = extract_pattern_types(pattern_data_file, pattern)
            candidates = build_candidate_pool(node_types, pattern_node_types, principle_node_type, principle_group)
            node_to_group, node_to_roles, role_to_candidates = propagate_groups_from_seed_nodes(candidates, pattern_links, forward_map, reverse_map, pattern_name, principle_group)

            grouped_candidates = build_grouped_candidates(node_to_group, node_to_roles, pattern_nodes)
            ng_nodes = {}
            ng_pattern_blocks = {}

            group_to_starts = {}
            group_to_ends = {}

            pattern_type = pattern_data.get("pattern_type")
        
        patterns[pattern_name] = {}
        if pattern_type == "surgical":
            pattern_trigger_lines = get_surgical_data(pattern_name, pattern_data, grouped_candidates, forward_map, links_detailed)
            patterns[pattern_name]["surgical"] = pattern_trigger_lines

        elif pattern_type == "dead_ends":
            if dead_ends:
                patterns[pattern_name]["dead_ends"] = list(dead_ends)

        else:
            for group_id, role_to_nodes in grouped_candidates.items():
                matched_nodes = set(chain.from_iterable(role_to_nodes.values()))
                starts, ends, contained = find_external_connections(forward_map, reverse_map, matched_nodes, node_to_roles)

                group_data = {
                    "start": (starts),
                    "end": (ends),
                    "contained": (contained)
                }

                ng_nodes[group_id] = group_data
                group_to_starts[group_id] = starts
                group_to_ends[group_id] = ends

            ng_pattern_blocks = build_ng_pattern_blocks_by_group(grouped_candidates, group_to_starts, group_to_ends, pattern_links, graph_links, links_detailed, principle_group)

            combined_output = {
                "ng_nodes": ng_nodes,
                "ng_pattern_blocks": ng_pattern_blocks
            }
            patterns[pattern_name] = combined_output
    print()
    export_to_json_pseudonode(ng_blocks_out, patterns)

# === Example Usage ===
if __name__ == "__main__":
    import sys

    try:
        json_data_path = sys.argv[1] #-- Uses Stage3's output.
        output_path = sys.argv[2]
        pattern_data_file_path = sys.argv[3]

    except:
        ng_blocks_out = "stage_3_tmp_CHAR_Skin_Head_v3_node_tracer.json"
        json_data_path = "stage_3_tmp_CHAR_Skin_Head_v3.json"
        pattern_data_file_path = "pattern_mapping.json"

    run(json_data_path, ng_blocks_out, pattern_data_file_path)
