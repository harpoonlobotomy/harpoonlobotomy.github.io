## written for Blender 4.3
# - harpoonlobotomy

## Combines the outputs of Stage2, Stage4 and the NodeTracer, into a singular JSON for the Template Generator script to use in Blender.

import json
from collections import OrderedDict
import os

remove_dead_ends = True

SOCKET_MAP = {
    "RGBA": {
        "Alpha": {"identifier": "Factor_Float", "index": 0},
        "X": {"identifier": "A_Color", "index": 6},
        "Y": {"identifier": "B_Color", "index": 7},
        "Result": {"identifier": "Result_Color", "index": 2}
    },
    "VECTOR": {
        "Alpha": {"identifier": "Factor_Float", "index": 0},
        "X": {"identifier": "A_Vector", "index": 4},
        "Y": {"identifier": "B_Vector", "index": 5},
        "Result": {"identifier": "Result_Vector", "index": 1},
        "MinOld": {"identifier": "From Min", "index": 1},
        "MaxOld": {"identifier": "From Max", "index": 2},
        "MinNew": {"identifier": "To Min", "index": 3},
        "MaxNew": {"identifier": "To Max", "index": 4}
    },
    "FLOAT_VECTOR": {
        #"Vector": {"identifier": "Vector", "index": 6},
        "Alpha": {"identifier": "Factor_Float", "index": 0},
        "X": {"identifier": "A_Vector", "index": 4},
        "Y": {"identifier": "B_Vector", "index": 5},
        "Result": {"identifier": "Result_Vector", "index": 1},
        "MinOld": {"identifier": "From Min", "index": 1},
        "MaxOld": {"identifier": "From Max", "index": 2},
        "MinNew": {"identifier": "To Min", "index": 3},
        "MaxNew": {"identifier": "To Max", "index": 4}
    },
    "VALUE": {
        "Alpha": {"identifier": "Factor_Float", "index": 0},
        "X": {"identifier": "A_Float", "index": 2},
        "Y": {"identifier": "B_Float", "index": 3},
        "Result": {"identifier": "Result_Float", "index": 0},
        "MinOld": {"identifier": "From_Min_FLOAT3", "index": 7},
        "MaxOld": {"identifier": "From_Max_FLOAT3", "index": 8},
        "MinNew": {"identifier": "To_Min_FLOAT3", "index": 9},
        "MaxNew": {"identifier": "To_Max_FLOAT3", "index": 10}
    },
    "FLOAT": {
        "Alpha": {"identifier": "Factor_Float", "index": 0},
        "X": {"identifier": "A_Float", "index": 2},
        "Y": {"identifier": "B_Float", "index": 3},
        "Result": {"identifier": "Result_Float", "index": 0},
        "MinOld": {"identifier": "From_Min_FLOAT3", "index": 7},
        "MaxOld": {"identifier": "From_Max_FLOAT3", "index": 8},
        "MinNew": {"identifier": "To_Min_FLOAT3", "index": 9},
        "MaxNew": {"identifier": "To_Max_FLOAT3", "index": 10}
    }
}

DEBUG_GROUPS = {
    "ng_blocks": False,
    "surgical": False
}

def debug_print(groups, *args, **kwargs):
#             ---------- debug_print("nodegroup_creation", "Setting up node:")
    if isinstance(groups, str):
        groups = [groups]
    if any(DEBUG_GROUPS.get(g, False) for g in groups):
        print(*args, **kwargs)


def load_json_files(first_data_path, second_data_path, blender_native_nodes_path, nodegroups_defs_path, ng_blocks_path):
    with open(first_data_path, "r", encoding="utf-8") as f1, \
         open(second_data_path, "r", encoding="utf-8") as f2, \
         open(blender_native_nodes_path, "r", encoding="utf-8") as f3, \
         open(nodegroups_defs_path, "r", encoding="utf-8-sig") as f4, \
         open(ng_blocks_path, "r", encoding="utf-8-sig") as f5:
        first_data = json.load(f1)
        second_data = json.load(f2)
        blender_native_nodes = json.load(f3)
        nodegroups_defs = json.load(f4)
        ng_blocks = json.load(f5)

    return first_data, second_data, blender_native_nodes, nodegroups_defs, ng_blocks

def extract_type(full_type):
    return full_type.split(" /")[0].strip()

def traverse_and_update(node, first_data, seen_node_types):
    if not isinstance(node, dict):
        return
    conn = node.get("Connection")
    if conn:
        for dir in ["From", "To"]:
            node_id = conn.get(f"{dir}_Node")
            node_type = conn.get(f"{dir}_Node_Type_Name")
            if node_id and node_type:
                clean_type = extract_type(node_type)
                if node_id in first_data["Nodes"]:
                    first_data["Nodes"][node_id]["Node_Type"] = clean_type
                    seen_node_types[node_id] = clean_type
    for child in node.get("Outputs", []):
        traverse_and_update(child, first_data, seen_node_types)

def update_node_types_from_second_data(second_data, first_data):
    seen_node_types = {}
    for entry in second_data.values():
        if isinstance(entry, list):
            for item in entry:
                traverse_and_update(item, first_data, seen_node_types)
        else:
            traverse_and_update(entry, first_data, seen_node_types)
    return seen_node_types

def enhance_nodes_with_blender_info(first_data, blender_native_nodes, nodegroups_defs):
    for node in first_data["Nodes"].values():
        node_type = node.get("Node_Type")
        if not node_type:
            continue

        blender_node = blender_native_nodes.get(node_type)
        if not blender_node:
            if node_type in nodegroups_defs:
                node["Is_NodeGroup"] = True
            continue

        node["Blender_type"] = blender_node.get("type")

        if "blend_type" in blender_node:
            node["Blend_Type"] = blender_node.get("blend_type")
            node["Data_Type"] = blender_node.get("data_type")
        if "operation" in blender_node:
            node["Blender_Operation"] = blender_node["operation"]
        if "autohide" in blender_node:
            node["Autohide"] = blender_node["autohide"]

        conn_name = None
        data_type = node["Data_Type"] = blender_node.get("data_type")

        blender_inputs_list = blender_node.get("inputs", [])
        connectors = node.get("m_Inputs", {}).get("Connectors", [])
        for i, conn in enumerate(connectors):
            if i < len(blender_inputs_list):
                socket = blender_inputs_list[i]
                conn["Socket_Identifier"] = socket.get("identifier")
                conn["blender_index"] = socket.get("index")
                conn['default_value'] = socket.get('default_value')
                conn_name = conn.get("Conn_Name")  # <-- Fix is here
                socket_info = SOCKET_MAP.get(data_type, {}).get(conn_name)

                if socket_info:
                    #print(f"{data_type}, {conn_name}")
                    conn["Socket_Identifier"] = socket_info["identifier"]
                    conn["blender_index"] = socket_info["index"]
                    if "default_value" in socket_info:
                        conn["default_value"] = socket_info["default_value"]

        blender_outputs_list = blender_node.get("outputs", [])
        connectors = node.get("m_Outputs", {}).get("Connectors", [])
        for i, conn in enumerate(connectors):
            if i < len(blender_outputs_list):
                socket = blender_outputs_list[i]
                conn["Socket_Identifier"] = socket.get("identifier")
                conn["blender_index"] = socket.get("index")
                conn_name = conn.get("Conn_Name")  # <-- Fix is here
                socket_info = SOCKET_MAP.get(data_type, {}).get(conn_name)
                if socket_info:
                    conn["Socket_Identifier"] = socket_info["identifier"]
                    conn["blender_index"] = socket_info["index"]

        if len(blender_inputs_list) == len(connectors) + 1:
            for socket in blender_inputs_list:
                identifier = socket.get("identifier", "").lower()
                if identifier.startswith("factor"):
                    if not any(conn.get("Socket_Identifier") == socket["identifier"] for conn in connectors):
                        connectors.append({
                            "Socket_Identifier": socket["identifier"],
                            "Default_Value": 1.0,
                            "blender_index": socket.get("index")
                        })
                        break


####---- add ng blocks support -------

def remove_dead_end_nodes(first_data, ng_blocks):

    dead_ends = ng_blocks["dead_ends"].get("dead_ends")
    if dead_ends:
        print(f"Dead {len(dead_ends)} end(s): {dead_ends}")

        for entry in dead_ends:
            first_data["Nodes"][entry].update({"dead_end_node": True})

    input_connection_list = []
    output_connection_list = []

    for conn in first_data["Connections"].values():
        input = conn.get("To_Socket")
        output = conn.get("From_Socket")
        input_connection_list.append(input)
        output_connection_list.append(output)

    def get_sockets(socket_list, direction, conn_list):
        counter = 0
        sockets = direction.get("Connectors")
        for sock in sockets:
            sock_id = sock["Socket_Id"]
            if sock_id not in conn_list:
                socket_list.add(sock_id)
            else:
                counter += 1
        return counter, socket_list

    node_has_no_conn = []
    for node_id, node_data in first_data["Nodes"].items():
        in_count = out_count = 0
        socket_list = set()
        inputs = node_data["m_Inputs"]
        insize = inputs.get("Size")
        if insize != 0: 
            in_count, socket_list = get_sockets(socket_list, inputs, input_connection_list)
        outputs = node_data["m_Outputs"]
        outsize = outputs.get("Size")
        if outsize != 0:
            out_count, socket_list = get_sockets(socket_list, outputs, output_connection_list)
        total_count = in_count + out_count

        if not total_count:
            node_has_no_conn.append(node_id)

    for node in node_has_no_conn:
        first_data["Nodes"][node].update({"dead_end_node": True})

    return first_data

def surgical_pattern(first_data, pattern, blender_native_nodes, nodegroups_defs):

    def blender_id_idx_from_name(blender_entry_for_node, direction, sockname):
        identifier = index = relevant_sockets = None
        relevant_sockets = blender_entry_for_node.get(direction)
        if relevant_sockets:
            for sock_info in relevant_sockets:
                if sock_info["name"] == sockname:
                    identifier = sock_info["identifier"]
                    index = sock_info["index"]
            if not identifier or not index:
                data_type = new_node_blender_entry.get("data_type")
                if data_type:
                        sock_info = get_socketmap_info(data_type, sockname)
                        identifier = sock_info["identifier"]
                        index = sock_info["index"]

            if identifier:
                return identifier, index
            else:
                print(f"Could not find identifier and/or index for socket {sockname}")
                return "None_Found", "None_Found"

        if not relevant_sockets:
            print(f"No sockets found for {direction} for this node.")
            return "None_Found", "None_Found"
        
    def check_for_additional_sockets(node_dict):
        inputcount = 1
        outputcount = 1
        extra_sockets = {}
        inadded = f"_{str(inputcount)}"
        outadded = f"_{str(outputcount)}"
        extra_sockets["inputs"] = {}
        extra_sockets["outputs"] = {}
        extra_to_socket = node_dict.get("added_to_sock" + inadded)
        extra_from_socket = node_dict.get("added_from_sock" + outadded)
        prev_sock_id = set()
        for item in node_dict.items():
            if extra_to_socket:
                added_sock_id = node_dict.get("added_to_sock_id" + inadded)
                if added_sock_id not in prev_sock_id:
                    node_name = node_dict.get("added_node")
                    blender_entry = blender_native_nodes.get(node_name)
                    added_to_identifier, added_to_index = blender_id_idx_from_name(blender_entry, "inputs", extra_to_socket)
                    extra_sockets["inputs"][inputcount] = {
                        "Socket_Id": added_sock_id,
                        "Conn_Type": "Added_Node",
                        "Conn_Name": extra_to_socket,
                        "Conn_Name_2": extra_to_socket,
                        "Socket_Identifier": added_to_identifier,
                        "blender_index": added_to_index
                    }
                    inputcount += 1
                    prev_sock_id.add(added_sock_id)

            if extra_from_socket:
                added_sock_id = node_dict.get("added_from_sock_id" + outadded)
                if added_sock_id not in prev_sock_id:
                    added_from_identifier, added_from_index = blender_id_idx_from_name(node_dict, "outputs", extra_from_socket)                    
                    extra_sockets["outputs"][outputcount] = {
                        "Socket_Id": added_sock_id,
                        "Conn_Type": "Added_Node",
                        "Conn_Name": extra_from_socket,
                        "Conn_Name_2": extra_from_socket,
                        "Socket_Identifier": added_from_identifier,
                        "blender_index": added_from_index
                    }
                    outputcount += 1
                    prev_sock_id.add(added_sock_id)

        if extra_sockets["inputs"] or extra_sockets["outputs"]:
            return extra_sockets
        else:
            return None

    def get_json_sockdata(connectors, in_out):

        for entry in in_out:
            count = 1
            new_socks = {}
            for sockdata in in_out.values():
                while count == len(in_out):
                    for key,v in sockdata.items():
                        new_socks.update({key:v})
                    count += 1
                connectors.append(new_socks)

    def get_socketmap_info(data_type, socketname):
        sock_info = SOCKET_MAP.get(data_type, {}).get(socketname)
        sock_data = {}
        if sock_info:
            sock_data["identifier"] = sock_info["identifier"]
            sock_data["index"] = sock_info["index"]
            if "default_value" in sock_info:
                sock_data["default_value"] = sock_info["default_value"]
            return sock_data        

    trigger_data = {}
    node_to_skip = trigger_number = None
    values = {}

    for trigger_data in pattern.values():
        linkdict = {}
        all_pattern_links = []
        added_node_dict = {}
        debug_print("surgical", " ")
        debug_print("surgical", " ")
        debug_print("surgical", "            -------------------------------------------------------")
        for trigger_def, data_full in trigger_data.items():
            debug_print("surgical", " ")
            debug_print("surgical", "      ----------------------------~  ", trigger_def, "  ~--------------------------------")
            debug_print("surgical", "            -------------------------------------------------------")
            debug_print("surgical", " ")
            debug_print("surgical", "trigger def, data_full: ", trigger_def, data_full)
            debug_print("surgical", " ")
            if len(str(trigger_def)) == 1:
                if trigger_number and trigger_def != trigger_number:
                    new_node_blender_entry = added_node_dict = None
                trigger_number = trigger_def

                for trigger_type, dataset in data_full.items():

                    startnode_id = next(iter(dataset.get('start_node').values()))
                    end_node_id = next(iter(dataset.get('end_node').values()))
                    node_to_skip = dataset.get("node_to_skip", {})
                if trigger_type == "skip_node":
                    debug_print("surgical", "Node to skip: ", node_to_skip)
                    if node_to_skip:
                        for key, value in node_to_skip.items():
                            first_data["Nodes"][value].update({"node_to_skip": True})
            elif str(trigger_def).startswith(trigger_number): ### I want to change this part. 


    ###########                                                       ################
    #                   GETTING DATA FROM VARIOUS SUBHEADERS.                        #
    ###########                                                       ################


                for trigger_type, dataset in data_full.items():
                    if "default_values" in trigger_def:
                        attrs = None
                        for vals_sock, default_vals in dataset.items():
                            vals_node = next(iter(data_full.keys()))
                            if default_vals:
                                values[vals_node] = {}
                                debug_print("surgical", "node, sock, vals: ", vals_node, vals_sock, default_vals)
                                attrs = {
                                    vals_sock: default_vals,
                                }
                                values[trigger_type] = attrs
                                debug_print("surgical", "values: ", values)

                if "add_node" in trigger_def:
                    added_node_dict[trigger_def] = {}
                    for k, v in data_full.items():
                        added_node_dict[trigger_def].update({k: v})

#------------------------------------------------------------------------------------------
                            ### ADD NEW NODES ###
                    if added_node_dict:
                        for k, v in added_node_dict.items():
                            node_dict =  added_node_dict[k]
                            for key, value in v.items():
                                added_node_name = node_dict.get("added_node")
                                added_node_id = node_dict.get("added_node_id")
                                added_to_sock = node_dict.get("added_to_sock")
                                added_to_sock_id = node_dict.get("added_to_sock_id")
                                added_from_sock = node_dict.get("added_from_sock")
                                added_from_sock_id = node_dict.get("added_from_sock_id")

                            added_node_entry = first_data["Nodes"][added_node_id] = {}
                            new_node_blender_entry = blender_native_nodes.get(added_node_name)

            ########                  if added node is a nodegroup            #########

                            start_node_data = first_data["Nodes"].get(startnode_id)
                            end_node_data = first_data["Nodes"].get(end_node_id)
                            fromnode_location = start_node_data.get("Location").values()
                            tonode_location = end_node_data.get("Location").values()
                            fromnodex, fromnodey = fromnode_location
                            tonodex, tonodey = tonode_location
                            combined_x = (fromnodex + tonodex) / 2
                            combined_y = (fromnodey + tonodey) / 2

                            primary_input_sockets = {
                                "Socket_Id": added_to_sock_id,
                                "Conn_Type": "z:Id",
                                "Conn_Name": added_to_sock,
                                "Conn_name_2": added_to_sock,
                            }

                            primary_output_sockets = {
                                "Socket_Id": added_from_sock_id,
                                "Conn_Type": "z:Id",
                                "Conn_Name": added_from_sock,
                                "Conn_name_2": added_from_sock
                            }

                            if not new_node_blender_entry:
                                if added_node_name in nodegroups_defs:
                                    added_node_entry.update({
                                        "Is_Nodegroup": True
                                    })
                                debug_print("surgical", f"Node {added_node_name} not found in native nodes.")
                                debug_print("surgical", "Only native nodes supported so far. Sorry.")      
            
                            else:
                                blender_type = new_node_blender_entry.get("type")
                                data_type = new_node_blender_entry.get("data_type")

                                added_to_identifier, added_to_index = blender_id_idx_from_name(new_node_blender_entry, "inputs", added_to_sock)
                                added_from_identifier, added_from_index = blender_id_idx_from_name(new_node_blender_entry, "outputs", added_from_sock)
                                id_index_info = (added_to_identifier, added_to_index, added_from_identifier, added_from_index)
                                for item in id_index_info:
                                    if item == "None_Found":
                                        debug_print("surgical", f"No additional data found for {str(item)} / {item}")
                                        item = None
                                
                                primary_input_sockets.update({
                                    "Socket_Identifier": added_to_identifier,
                                    "blender_index": added_to_index
                                })

                                primary_output_sockets.update({
                                    "Socket_Identifier": added_from_identifier,
                                    "blender_index": added_from_index
                                })

                            added_node_entry.update({
                                    "Node_Id": added_node_id,
                                    "Node_Name": added_node_name,
                                    "Node_Type": added_node_name,
                                    "Autohide": True,
                                    "d2p1_Attributes": {},
                                    "Location": {
                                        "x": combined_x,
                                        "y": combined_y
                                    },
                                    "m_Inputs": {
                                        "Connectors": [primary_input_sockets]
                                    },
                                    "m_Outputs": {
                                        "Connectors": [primary_output_sockets]
                                    }})

                            default_vals = values.get(added_node_name)
                            debug_print("surgical", f"Values, added_node_name: {values}, {added_node_name}, default_vals: {default_vals}")
                            if default_vals and default_vals is not None:
                                debug_print("surgical", "Default vals: ", default_vals, "for ", added_node_name)
                                for k, v in default_vals.items():
                                    added_node_entry["d2p1_Attributes"].update({
                                            k: v
                                    })

                            if blender_type:
                                added_node_entry.update({"Blender_type": blender_type, "Data_Type": data_type})
                            
                            debug_print("surgical", "added node entry.get(location) immediately after creation: ", added_node_entry.get("Location"))

                            extra_sockets = check_for_additional_sockets(node_dict)
                            if extra_sockets:
                                inputs = outputs = None
                                inputs = extra_sockets.get("inputs", {})
                                outputs = extra_sockets.get("outputs", {})

                                if inputs:
                                    input_connectors = first_data["Nodes"][added_node_id].get("m_Inputs", {}).get("Connectors", [])
                                    get_json_sockdata(input_connectors, inputs)
                                if outputs:
                                    output_connectors = first_data["Nodes"][added_node_id].get("m_Outputs", {}).get("Connectors", [])
                                    get_json_sockdata(output_connectors, outputs)

            def find_connections_from_node_id(node_id, socketname, direction):
                socket_id = socketname
                firstdata_entry = first_data["Nodes"].get(node_id)
                connectors = firstdata_entry.get(direction).get("Connectors")
                node_type = firstdata_entry.get("Node_Type")
                for sockets in connectors:
                    sockname = sockets.get("Conn_Name")
                    sock_id = sockets.get("Socket_Id")
                    if sockname == socketname:
                        socket_id = sockets.get("Socket_Id")
                        return socket_id
                    elif sock_id == socketname:
                        socket_id = sock_id
                        return socket_id

            if "link" in trigger_def:
                linkdict[trigger_def] = {}
                link = linkdict[trigger_def] = {}
                for key, value in data_full.items():
                    linklist = []
                    for v in value.values():
                        linklist.append(v)
                    fromnode, fromsock, tonode, tosock = linklist
                    if "___" in fromsock:
                        def create_new_socket(socket, node, direction):
                            socket_split = socket.split("___")[0]
                            socket_id = find_connections_from_node_id(node, socket_split, direction)
                            if not socket_id:
                                socket_id = socket + "___" + node
                            
                                connectors = first_data["Nodes"][node].get(direction, {}).get("Connectors", [])
                                connectors.append({
                                    "Socket_Id": socket_id,
                                    "Conn_Type": "z:Id",
                                    "Conn_Name": socket.replace("___unknown", "")
                                })
                            return socket_id

                        fromsock = fromsock.replace("___unknown", "")
                        fromsock = create_new_socket(fromsock, fromnode, "m_Outputs")
                    if "___" in tosock:
                        tosock = create_new_socket(tosock, tonode, "m_Inputs")

                    linklist = fromnode, fromsock, tonode, tosock
                    link.update({key: linklist})

            ### ------------------------------###
            ##       ADD ALL NEW LINKS          #
            ###-------------------------------###

        for i, link_entry in linkdict.items():
            for i, link in link_entry.items():
                fromnode, fromsock, tonode, tosock = link
                if not fromsock.isdigit() and  "_" not in fromsock:
                    fromsock = find_connections_from_node_id(fromnode, fromsock, "m_Outputs")
                if not tosock.isdigit() and "_" not in tosock:
                    tosock = find_connections_from_node_id(tonode, tosock, "m_Inputs")

                link = fromnode, fromsock, tonode, tosock
                all_pattern_links.append(link)

    count_1 = 0
    debug_print("surgical", "ALL PATTERN LINKS: ", all_pattern_links)
    for link in all_pattern_links:
        fromnode, fromsock, tonode, tosock = link
        connection_id = fromnode + str(count_1) + tonode
        count_1 += 1
        firstdata_conn = first_data["Connections"][connection_id] = {}
        firstdata_conn.update({
            "z:Id": connection_id,
            "From_Socket": fromsock,
            "From_Conn_Type": "z:Id",
            "To_Socket": tosock,
            "To_Conn_Type": "z:Ref"
        })

    debug_print("surgical", '\n')
    debug_print("surgical", "Leaving to start the next pattern.")    
    debug_print("surgical", "________________________________________________________________________")
    debug_print("surgical", '\n' * 3)

def add_ng_block_data(first_data, ng_blocks, blender_native_nodes, nodegroups_defs):

    for pattern in ng_blocks:
        patt_name = pattern
        if "remove_dead_ends" in str(patt_name):
            pattern_type = patt_name
        else:
            debug_print("ng_blocks", patt_name)
            pattern_type = ng_blocks[pattern].keys()

        if "surgical" in str(pattern_type):
            test = ng_blocks[pattern]["surgical"]
            if test:
                surgical_pattern(first_data, ng_blocks[pattern], blender_native_nodes, nodegroups_defs)
        elif "dead_ends" in str(patt_name) and remove_dead_ends:
            if not ng_blocks[pattern].get("dead_ends"):
                continue
            first_data = remove_dead_end_nodes(first_data, ng_blocks)
        else:
            for group_id, group_data in ng_blocks[patt_name]["ng_nodes"].items():
                debug_print("ng blocks group id: ", group_id)
                debug_print("ng_blocks", group_id)
                for state in ["start", "end", "contained"]:
                    nodes_dict = group_data.get(state, {})
                    for node_id, node in nodes_dict.items():
                        firstdata_node_id = first_data["Nodes"].get(node_id)
                        if firstdata_node_id:
                            node=first_data["Nodes"][node_id]
                            debug_print("ng_blocks", f"NodeGroup Block ID: {group_id} // State: {state}")
                            node["ng_block"] = group_id
                            node["ng_block_role"] = nodes_dict[node_id]
                            node["ng_block_state"] = state
                else:
                    continue  # only runs if inner loop did NOT break
                break 

def reorder_node_fields(node):
    desired_order = [
        "Node_Id",
        "Node_Name",
        "Node_Type",
        "Is_Pattern",
        "ng_block",
        "ng_block_role",
        "ng_block_state",
        "Blender_type",
        "Data_Type",
        "Blend_Type",
        "Blender_Operation",
        "Is_NodeGroup",
        "Autohide",
        "d2p1_Attributes",
        "Location",
        "m_Inputs",
        "m_Outputs",
        "Internal_Connectors"
    ]
    ordered = OrderedDict()
    for key in desired_order:
        if key in node:
            ordered[key] = node[key]
    for key in node:
        if key not in ordered:
            ordered[key] = node[key]
    return ordered

def reorder_all_nodes(first_data):
    for node_id in first_data.get("Nodes", {}):
        node = first_data["Nodes"][node_id]
        first_data["Nodes"][node_id] = reorder_node_fields(node)

def collect_missing_node_types(first_data, blender_native_nodes, nodegroups_defs):
    missing_node_types = sorted({
        node.get("Node_Type")
        for node in first_data["Nodes"].values()
        if node.get("Node_Type") and node.get("Node_Type") not in blender_native_nodes
    })

    truly_missing = [nt for nt in missing_node_types if nt not in nodegroups_defs]
    return truly_missing

def write_missing_node_types(truly_missing, missing_nodes_output_path):
    with open(missing_nodes_output_path, "w", encoding="utf-8") as f_missing:
        json.dump({
            "truly_missing_node_types": truly_missing
        }, f_missing, indent=2)
    print(f"[Info]  Wrote missing and truly missing node types to '{missing_nodes_output_path}'")

def add_ng_blocks(first_data, ng_blocks):

    for pattern in ng_blocks:
        if pattern != "dead_ends":
            pattern_type = ng_blocks[pattern].keys()
            if "surgical" not in str(pattern_type):
                patt_name = pattern
                for node_id in ng_blocks[patt_name]["ng_pattern_blocks"]:
                    debug_print("ng_blocks", node_id)
                    node = ng_blocks[patt_name]["ng_pattern_blocks"][node_id]
                    node["Is_NodeGroup"] = True
                    node["Is_Pattern"] = True
                    first_data["Nodes"][node_id] = (node)


def d2p1_to_sockets(first_data, blender_native_nodes, nodegroups_defs):

    exclusions = ['GroupName', 'Parameter', 'ParameterName', 'Location']
    for node, data in first_data["Nodes"].items():
        node_name = data.get("Node_Name")
        worth_trying = False
        d2p1_attrs = data.get("d2p1_Attributes")
        if d2p1_attrs:
            for item in d2p1_attrs:
                if item in exclusions:
                    continue
                else:
                    worth_trying = True
            if worth_trying:
                blender_data = blender_native_nodes.get(node_name)
                if blender_data:
                    in_identifiers = set()
                    in_socks_whole = {}
                    input_sockets = blender_data["inputs"]
                    for input in input_sockets:
                        id = input.get("identifier")
                        in_identifiers.add(id)
                        in_socks_whole[id] = input
                    for item, value in d2p1_attrs.items():
                        for socket in input_sockets:
                            identifier = socket.get("identifier")
                            if identifier in in_identifiers:
                                if identifier == item:
                                    found = False
                                    connectors = data.get("m_Inputs").get("Connectors", [])
                                    for connector in connectors:
                                        if "Socket_Identifier" == item:
                                            connector.update({
                                                "default_value": value
                                            })
                                            found = True
                                            break
                                    if not found:
                                        in_socks_whole[identifier].update({"default_value": value})
                                        connectors.append(in_socks_whole[identifier])

def correct_materialnode_type(first_data):
    try:
        for node in first_data["Nodes"].values():
            if node.get("Node_Type") == "MaterialNode":
                attrs = node.get("d2p1_Attributes", {})
                blend_mode = attrs.get("BlendMode")
                if blend_mode == "Additive":
                    node["Node_Type"] = "MaterialNode_Additive"
    except Exception as e:
        print("[Warning]  Failed to correct nodetype: ", e)

    return first_data

def write_reordered_output(first_data, reordered_output_path):
    with open(reordered_output_path, 'w', encoding='utf-8') as f_out:
        json.dump(first_data, f_out, indent=2)
    print(f"[Info] Wrote reordered data to '{reordered_output_path}'")

def run(first_data_path, second_data_path, blender_native_nodes_path, nodegroups_defs_path, ng_blocks_path, output_path):
    missing_nodes_output_path = os.path.splitext(output_path)[0] + "_missing_nodes.json"

    try:
        first_data, second_data, blender_native_nodes, nodegroups_defs, ng_blocks = load_json_files(
            first_data_path, second_data_path, blender_native_nodes_path, nodegroups_defs_path, ng_blocks_path)
    except Exception as e:
        print(f"[Warning]  Failed to load JSON files: {e}")
    update_node_types_from_second_data(second_data, first_data)
    enhance_nodes_with_blender_info(first_data, blender_native_nodes, nodegroups_defs)
    try:
        add_ng_block_data(first_data, ng_blocks, blender_native_nodes, nodegroups_defs)
    except Exception as e:
        print("[Warning]  Failed to add ng_block data. Reason: ", e)

    truly_missing = collect_missing_node_types(first_data, blender_native_nodes, nodegroups_defs)
    if truly_missing:
        write_missing_node_types(truly_missing, missing_nodes_output_path)
    else:
        print("[Info]  No missing node types found.")

    add_ng_blocks(first_data, ng_blocks)
    d2p1_to_sockets(first_data, blender_native_nodes, nodegroups_defs)
    reorder_all_nodes(first_data)
    correct_materialnode_type(first_data)
    write_reordered_output(first_data, output_path)

if __name__ == "__main__":
    import sys
    import os
    try:
        if len(sys.argv) < 7:
            print("Usage: python LSMG_stage5_merge_2and5_final_output_ngblocks_01.py <stage2.json> <stage4.json> <blender_native.json> <nodegroups.json> <ng_blocks.json> <output.json>")
        first_data_path = sys.argv[1]
        second_data_path = sys.argv[2]
        blender_native_nodes_path = sys.argv[3]
        nodegroups_defs_path = sys.argv[4]
        ng_blocks_path = sys.argv[5]
        output_path = sys.argv[6]
        
    except:
        print("No args, using hardcoded inputs.")
        first_data_path = r"F:\test\changed_pseudonode_again\stage_2_tmp_CHAR_Skin_Head_v3.json"
        second_data_path = r"F:\test\changed_pseudonode_again\stage_4_tmp_CHAR_Skin_Head_v3.json"
        blender_native_nodes_path = r"F:\Python_Scripts\utilities\access_point_scripts\native_node_ref.json" 
        nodegroups_defs_path = r"F:\Python_Scripts\utilities\access_point_scripts\nodegroup_blueprints_new.json" 
        ng_blocks_path = r"F:\test\changed_pseudonode_again\stage_3_tmp_CHAR_Skin_Head_v3_node_trace_changes_tester.json"
        output_path = r"F:\test\changed_pseudonode_again\stage_5_output_w_node_sequence_CHAR_Skin_Head_v3_02.json"
    run(first_data_path, second_data_path, blender_native_nodes_path, nodegroups_defs_path, ng_blocks_path, output_path)
    
