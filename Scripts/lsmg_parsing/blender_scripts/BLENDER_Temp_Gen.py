# Written for Blender vers 4.3
# - harpoonlobotomy

import bpy
import json
import os
import sys
from collections import Counter
from collections import defaultdict
import importlib
import re
from datetime import datetime
from pprint import pprint
import sqlite3
from mathutils import Vector

global csv_output_dict

tempgen_version = "1.5.0"

csv_output_dict = {
    "tempgen_version": tempgen_version
}
csv_notes = "2026_revival"

localpath = r"C:\Users\Gabriel\Documents\_PROJECTS\DIGITAL\BG3_LSMG\BG3_Material_+_Template_Generator"
## F:\test\wrapper_script_test_output_changing_parser1\stage_5_tmp_CHAR_Skin_Body.json

remove_existing_nodegroups = False
node_id_labels = False ## Useful for debugging but breaks many params that rely on labels.
recreate_nodegroups = True
frame_with_id = False ## just a frame with id, name behind nodes. Not error related.
no_frames = True ## for error-type frames; does not override 'frame with id' if that is true.

# === CONFIG===
NODEGROUP_JSON_PATH = localpath + "\\nodegroup_blueprints.json"
print(f"Nodegroup json path: {NODEGROUP_JSON_PATH}")
SQLITE_PATH = r"C:\Users\Gabriel\Documents\_PROJECTS\DIGITAL\BG3_LSMG\Master_Asset_Database_2027.db"
csv_path = r"C:\Users\Gabriel\Documents\_PROJECTS\DIGITAL\BG3_LSMG\BG3_Material_+_Template_Generator\matgen_logs\tempgen_runtime_logs.csv"

track_nodes = []#"LinearInterpolateNode_1768_0_1", "RemapNode_vector_455_0_1", "RemapNode_vector"]#, "blood_dirt_bruises_sweat_4ch"]#"1588", "1965"]  No reason it can't be types instead, right?
track_sockets = []#"Vector_Result_0_1", "Result_X_1_1", "X_B_0_1", "Y_B_1_1"]

node_instance_map = {}  # key: node_id (int), value: actual Blender node instance
global_socket_map = {} # global_socket_map[node_id][socket_id] = socket
texture_nodegroups = set()
texture_data = {}
used_connectors = set()
created_groups = {}
temp_nodes = set()

counts = Counter()

COLOR_NAME_TO_TAG = {
    "none": "NONE",
    "yellow": "COLOR",
    "blue": "CONVERTER",
    "red": "INPUT",
    "black": "OUTPUT",
    "teal": "SCRIPT",
    "green": "SHADER",
    "orange": "TEXTURE",
    "purple": "VECTOR",
}

DEBUG_GROUPS = {
    "native_nodes": False,
    "nodegroup_creation": False,
    "nodegroup_setup": False,
    "errors": True,
    "sockets": False,
    "other": False,
    "links": False,
    "nodegroup_connectors": False,
    "4ch_requirements": False,
    "pattern": False,
    "sets_creation": False,
    "setup": True,
    "track_nodes": True,
    "UV_maps": False,
    "shell_nodegroups": False,
    "W_redirect": False,
    "internal_nodegroup_creation": False,
    "ng_block_setup": False
}

special_template_keys = ["Hair", "Fur", "Feathers"]

template_data = {
    "template_path": r"Public/Shared/Assets/Materials/Effects/Model/VFX_Model_AlphaTest_BASE_CINE_WINGS_TwoSided_WAlpha_FX_01.lsf",
    "template_name": "VFX_Model_AlphaTest_Base_Cine_Wings",
    "force_new_template": False,
    "force_new_template_file": False,
    "start_at_val": 1,
    "disable_patterns": False,
    "suppress_dead_nodes": False,
    "recreate_nodegroups": False
}

def debug_print(groups, *args, **kwargs): #             ---------- debug_print("nodegroup_creation", "Setting up node:")
    if isinstance(groups, str):
        groups = [groups]
    if any(DEBUG_GROUPS.get(g, False) for g in groups):
        print(*args, **kwargs)

def get_template_name(template_data):

    global recreate_nodegroups
    global suppress_dead_nodes

    template_base_path = r"C:\Program Files (x86)\Steam\steamapps\common\Baldurs Gate 3\Data\Editor\Mods"
    output_folder = r"C:\Users\Gabriel\Documents\_PROJECTS\DIGITAL\BG3_LSMG\BG3_Material_+_Template_Generator\lsmg_outputs"

    template_name = template_data.get("template_name", "DefaultName")
    force_new_template = template_data.get("force_new_template", False)
    force_new_template_file = template_data.get("force_new_template_file", False)
    start_at = template_data.get("start_at_val", 1)
    recreate_nodegroups = template_data.get("recreate_nodegroups", False)
    disable_patterns = template_data.get("disable_patterns", False)
    suppress_dead_nodes = template_data.get("suppress_dead_nodes", False)
    sourcefile = template_data.get("template_path", "DefaultName")
    db_path = str(sourcefile)

    if "F:/" in db_path.upper():
        db_path = db_path.replace("F:","D:")
        print("Replaced F: with D:") #FIXME

    if "/" in db_path:
        if db_path:
            db_path = db_path.translate(str.maketrans("", "", "()',"))
            db_path = db_path.replace("lsf", "lsmg")

            _, split_path = db_path.split("/", 1)
            template_path = os.path.join(template_base_path, split_path)
            template_path = template_path.replace("/", "\\")
            template_name = os.path.basename(template_path)
            template_name = template_name.replace(".lsmg", "")

            debug_print("setup",f"template_name: {template_name} // force_new_template: {force_new_template} // force_new_template_file: {force_new_template_file} // disable_patterns: {disable_patterns} // recreate_nodegroups: {recreate_nodegroups}")
            output_filename = "stage_5_tmp_" + template_name + ".json"
            final_file_path = os.path.join(output_folder, output_filename)

    csv_output_dict.update({
        "output_folder": output_folder,
        "template_name": template_name,
        "template_path": split_path,
        "force_new_template": force_new_template,
        "force_new_template_file": force_new_template_file,
        "start-at": start_at,
        "recreate_nodegroups": recreate_nodegroups,
        "disable_patterns": disable_patterns,
        "node_id_labels":node_id_labels,
        "suppress_dead_nodes": suppress_dead_nodes})
    
    if template_name:
        if os.path.exists(final_file_path) and force_new_template_file is not True:
            debug_print("setup", f"Not creating new template file; it already exists: ")
            debug_print("setup", f"  -  {final_file_path}")
            return template_name, final_file_path
        else:
            debug_print("setup", f"Creating new template file: {final_file_path}.")
            wrapper = localpath + "//LSMG_5Stage_Wrapper.py"
            if disable_patterns:
                print("Patterns are disabled, proceeding with template generation accordingly. \n")
                cmd = [
                    "python", wrapper, template_path, "--named-temp",
                    "--temp-dir", output_folder,
                    "--start-at", str(start_at),
                    "--disable_patterns", "True"
                ]
            else:
                print("Patterns are enabled, proceeding with template generation accordingly. \n")
                cmd = [
                    "python", wrapper, template_path, "--named-temp",
                    "--temp-dir", output_folder,
                    "--start-at", str(start_at)
                ]

            import subprocess
            result = subprocess.run(cmd, capture_output=True, text=True)

            debug_print("setup", f"{result.stdout}")

            output_filename = "stage_5_tmp_" + template_name + ".json"
            final_file_path = os.path.join(output_folder, output_filename)
            if os.path.exists(final_file_path):
                debug_print("setup", "                   [[Template file generated.]]")
            else:
                print(f"Failed to generate file for {template_name}.")
                return None, None

    else:
        print("Could not find template files No template name given; returning early.")
        return None, None

    return template_name, final_file_path

def clear_all_ng_from_file(): # === delete all nodegroups - toggle in config
    if remove_existing_nodegroups == True:
        count = 0
        for node_group in list(bpy.data.node_groups):  # Make a copy of the list to avoid modifying the list while iterating
            bpy.data.node_groups.remove(node_group)
            count += 1
        print(f"Cleared all {count} nodegroups from file")
        debug_print("other", f"Cleared {count} existing nodegroups from file.")

def normalize_name(name):
    if not name:
        return ""
    return name.lower().replace(" ", "").removeprefix("mat")

def add_frame_with_id(loc, node_id, node_name, node_tree):
    
    if add_frame_with_id:
        label = str(node_id) + "_" + str(node_name)
        main_size = 180
        frame = node_tree.nodes.new("NodeFrame")
        frame.location = Vector(loc)
        frame.width = main_size
        frame.height = main_size
        frame.label = label
        frame.use_custom_color = True
        frame.color = (0.224, 0.412, 0.453) # make it a range of colours maybe. Not sure how to pick. Will think about it.

def retest_connections_from_connection_list(connections_list, node_tree, global_socket_map):
 
    actual_link_exists = False
    socket_to_node = {
        socket_id: node_id
        for node_id, sockets in global_socket_map.items()
        for socket_id in sockets
    }

    for conn in connections_list:
        from_sid = conn["from_socket"]
        to_sid = conn["to_socket"]
        from_nid = socket_to_node.get(from_sid)
        to_nid = socket_to_node.get(to_sid)
        #print("From sid, to sid, from nid, to nid: ", from_sid, to_sid, from_nid, to_nid)
        try:
            from_socket = global_socket_map[from_nid].get(from_sid)
            to_socket = global_socket_map[to_nid].get(to_sid)

            actual_link_exists = any(
                l.from_socket == from_socket and l.to_socket == to_socket
                for l in node_tree.links
            )
        except Exception as e:
            debug_print("links", f"No link: {e}")
            debug_print("links", f"fromnid, fromsid, from socket, tonid, tosid, tosocket : ", from_nid, from_sid, from_socket, to_nid, to_sid, to_socket)
            debug_print("links", "-----------------------------------------")
            actual_link_exists = False
            continue

        if not actual_link_exists:
            if not no_frames:
                node = node_instance_map.get(from_nid)
                node_name = node.name
                loc_1 = node.location
                node = node_instance_map.get(to_nid)
                loc_2 = node.location
                if loc_1 and loc_2:
                    loc = (loc_1 + loc_2) / 2
                else:
                    loc = loc_1   
                node_id = from_nid + "_" + to_nid
                add_frame_with_id(loc, node_id, node_name, node_tree)

def add_frame(issue, node_id, socket_id, socket_inout, link, error, connections_list, node_tree, global_socket_map):
    
    if no_frames:
        return
    key_list = []
    value_list = []

    label_map = {
        "issue": issue,
        "node_id": node_id,
        "socket_id": socket_id,
        "socket_inout": socket_inout,
        "link": link,
        "error": error
    }

    for name, value in label_map.items():
        if not value:
            pass
        else:
            key_list.append(name)
            key_label = str(key_list)
            value_list.append(value)
            value_label = str(value_list)

    def make_frame(label, node, node_tree, main_size):
        loc = node.location
        frame = node_tree.nodes.new("NodeFrame")
        frame.width = main_size
        frame.height = main_size
        a = main_size/2
        b = main_size/5 * -1
        offset = Vector((b, a))
        frame.location = loc + offset
        frame.label = label
        frame.use_custom_color = True
        frame.color = (0.224043, 0.412141, 0.453039)

    if node_id:
        node = node_instance_map.get(node_id)
        mapped_node = global_socket_map.get(node_id)

        if socket_id:
            socket = mapped_node.get(socket_id)
            if socket:
                if socket.is_linked:
                    print#("Socket is linked: ", socket.is_linked)
            else:
                if node:
                    make_frame(value_label, node, node_tree, 250)
                    make_frame(key_label, node, node_tree, 180)
                else:
                    for k, v in mapped_node.items():
                        print("k, v in mapped node items: socket ID but no socket: k, v, type(k), type(v):  ", k, v, type(k), type(v))

def map_native_connectors(node_type, node_id, node_instance, connectors_json, node_tree, connections_list):
    mapping = {}

    if "PassthroughNode" in node_type:
        set_reroute_type(node_instance,  node_tree, node_type)

    # Create a lookup for actual socket objects
    input_sockets = list(node_instance.inputs)
    output_sockets = list(node_instance.outputs)

    from_id = [conn.get("from_socket") for conn in connections_list]
    to_id = [conn.get("to_socket") for conn in connections_list]
    if node_id in track_nodes:
        print(".------------------------------")
        print("Node_type in native mapping: ", node_type)

    for conn in connectors_json:
        socket_id = conn.get("Socket_Id")

        if socket_id in from_id:
            if socket_id in track_sockets:
                print(f"From_Socket == Socket_Id: {socket_id}")
            used_connectors.add(socket_id)
        elif socket_id in to_id:
            if socket_id in track_sockets:
                print(f"To_Socket == Socket_Id: {socket_id}")
            used_connectors.add(socket_id)

    try:
        for conn in connectors_json:
            socket_id = conn.get("Socket_Id")

            if socket_id not in used_connectors:
                debug_print("sockets", f"Socket ID {socket_id} not used")
                continue

            is_input = socket_id in to_id
            is_output = socket_id in from_id

            if is_input:
                relevant_sockets = input_sockets
            elif is_output:
                relevant_sockets = output_sockets
            else:
                continue

            index = conn.get("blender_index")
            conn_2 = conn.get("Conn_name_2")
            socket = None

            if index is not None:
                try:
                    index = int(index)
                    socket = (
                        node_instance.inputs[index]
                        if conn.get("Socket_Id") in to_id else
                        node_instance.outputs[index]
                    )
                    mapping[conn["Socket_Id"]] = socket
                except (IndexError, ValueError):
                    print(f"[Warning] Invalid socket index {index}, at socket {socket_id} on node {node_id} // {node_instance.name}")
            else:
                if "Combine" in node_type and conn_2 == "Value4":
                    debug_print("4ch_requirements", f"Socket {conn_2}/{socket_id} is {node_type} - ignore.")

            if socket is None:
                written_name = conn.get("Conn_Name")
                print(f"No socket obj found yet. Conn Name: {written_name}")
                for sock in relevant_sockets:
                    if sock.name == written_name:
                        print("Sock name matches written name. Matching: ", sock.name, written_name, socket_id)
                        socket = sock
                    elif len(relevant_sockets) == 1:
                        socket = sock
                    
            if socket_id is None:
                print(f"[Warning] Connector missing Socket_Id: {conn}")
            mapping[socket_id] = socket

    except Exception as e:
        print(f"[ERROR] map_native_connections failed for node {node_id}: {e}")
        import traceback
        traceback.print_exc()
    return mapping

def map_ng_connections(connectors_json, sockets_internal, node_id, node_instance, blender_sockets, node_type, connections_list, used_connectors, template_file_nodes):
    mapping = {}
    node_id = node_id

    valid_input_sockets = {s.name for s in node_instance.inputs}
    valid_output_sockets = {s.name for s in node_instance.outputs}

    input_sockets = list(node_instance.inputs)
    output_sockets = list(node_instance.outputs)

## -----------   Get 'used_connectors' set first -------------
    from_id = [conn.get("from_socket") for conn in connections_list]
    to_id = [conn.get("to_socket") for conn in connections_list]

    pattern_socket_ids = set()

    for node_id, node_data in template_file_nodes.items():
        if node_data.get("Is_Pattern"):
            outputs = node_data.get("m_Outputs", {})
            connectors = outputs.get("Connectors", [])
            for conn in connectors:
                socket_id = conn.get("Socket_Id")
                if socket_id is not None:
                    pattern_socket_ids.add(str(socket_id))
            inputs = node_data.get("m_Inputs", {})
            connectors = inputs.get("Connectors", [])
            for conn in connectors:
                socket_id = conn.get("Socket_Id")
                if socket_id is not None:
                    pattern_socket_ids.add(str(socket_id))

    for conn in connectors_json:
        socket_id = conn.get("Socket_Id")
        if socket_id in track_sockets:
             print("Socket ID is in track_sockets: ", conn)
        if node_id in track_nodes:
            print("Conn for tracked nodes: ", conn)
        if socket_id in from_id or socket_id in to_id:
            used_connectors.add(socket_id)
            if socket_id in track_sockets or node_id in track_nodes:
                 print(conn)
        if socket_id in pattern_socket_ids:
            used_connectors.add(socket_id)
            if socket_id in track_sockets or node_id in track_nodes:
                 print(conn)

## ----------- Now actually start matching sockets -------------
    try:
        for conn in connectors_json:
            socket_id = conn.get("Socket_Id")
            if socket_id not in used_connectors:
                debug_print("sockets", "Socket ID not in used connectors: on next line.")
                continue

            is_input = socket_id in to_id
            is_output = socket_id in from_id

            if is_input:
                relevant_sockets = input_sockets
                valid_sockets = valid_input_sockets
            elif is_output:
                relevant_sockets = output_sockets
                valid_sockets = valid_output_sockets
            else:
                print("Socket is neither input or output: ", socket_id)
                continue

            socket_id = conn.get("Socket_Id")
            if socket_id in track_sockets or node_id in track_nodes:
                 print(f"For conn in connectors json // track sockets: {conn}")
            if socket_id in pattern_socket_ids:
                conn_name = f"{conn.get('Conn_name_2') or ''}/{conn.get('Conn_Name') or ''}"
                conn_2 = conn.get("Conn_Name")
            else:
                conn_name = conn.get("Conn_Name")
                conn_2 = conn.get("Conn_name_2")

            int_out = int_in = socket = None

            for ic in sockets_internal:
                if ic.get("ID") == socket_id:
                    raw_socket = ic.get("Socket", "")
                    match = re.match(r"m_Output(.+)", raw_socket)
                    if match:
                        int_out = match.group(1)
                    else:
                        match = re.match(r"m_Input(.+)", raw_socket)
                        if match:
                            int_in = match.group(1)

            if any(x in valid_sockets for x in (conn_name, conn_2, int_out, int_in)):
                for sock in relevant_sockets:
                    if sock.name in (conn_name, conn_2, int_out, int_in):
                        socket = sock
                        if socket_id in track_sockets or node_id in track_nodes:
                            print(f"Tracked socket found in relevant_sockets for {conn_name}//{conn_2}/{int_out}/{int_in}: {relevant_sockets}")
                        break

            elif conn_name:
                for sock in blender_sockets:          
                    if socket_id in track_sockets:
                        print(f"socket `{sock}` found in relevant_sockets for {conn_name}//{conn_2}/{int_out}/{int_in}: {relevant_sockets}")
                    if normalize_name(sock.name) == normalize_name(conn_name):
                        socket = sock
                        break
                    elif len(blender_sockets) == 1:
                        socket = sock
                        if socket_id in track_sockets:
                            print(f"only one socket available for {conn_name}: {valid_sockets}")

                    elif sock.name in conn_name and conn_name != "":
                        socket = sock
                        if socket_id in track_sockets:
                            print(f"Elif conn name in sock name:: Conn name: {conn_name} // sockets: {sock}")

            else:
                if len(valid_sockets) == 1:
                    for sock in relevant_sockets:
                        socket = sock
                    if socket_id in track_sockets:
                        print(f"only one socket available for {conn_name}: {valid_sockets}")

            if socket_id is None:
                print("Socket ID is None for node_id ", node_id, valid_sockets)
                debug_print(["sockets", "errors"], f"[Warning] Connector missing Socket_Id: {conn}")

            if socket != None:
                mapping[socket_id] = socket
            
            else:
                print(f"Failed to find sockets for nodegroup {node_instance.name}, conn: ", conn)

    except Exception as e:
        print(f"[ERROR] map_ng_connections failed for node {node_id}: {e}")
        import traceback
        traceback.print_exc()
    return mapping

def map_socket_ids_to_blender_sockets(node_data, node_instance, connections_list, node_tree, template_file_nodes):
    node_id = node_data["Node_Id"]
    node_type = node_data["Node_Type"]
    inputs_internal = [ic for ic in node_data.get("Internal_Connectors", []) if ic.get("Socket", "").startswith("m_Input")]
    outputs_internal = [ic for ic in node_data.get("Internal_Connectors", []) if ic.get("Socket", "").startswith("m_Output")]

    if node_id in track_nodes:
        print(f"Inside map_socket_ids_to_blender_sockets // node data:       {node_data}")
    is_nodeblock = "ng_block" in node_data
    is_native = "Blender_type" in node_data

    if is_native and not is_nodeblock:
        inputs = map_native_connectors(node_type, node_id, node_instance, node_data.get("m_Inputs", {}).get("Connectors", []), node_tree, connections_list)
        outputs = map_native_connectors(node_type, node_id, node_instance, node_data.get("m_Outputs", {}).get("Connectors", []), node_tree, connections_list)
    else:
        inputs = map_ng_connections(node_data.get("m_Inputs", {}).get("Connectors", []), inputs_internal, node_id, node_instance, node_instance.inputs, node_type, connections_list, used_connectors, template_file_nodes)
        outputs = map_ng_connections(node_data.get("m_Outputs", {}).get("Connectors", []), outputs_internal, node_id, node_instance, node_instance.outputs, node_type, connections_list, used_connectors, template_file_nodes)

    if node_id in track_nodes:
        print(f"{node_id} has just left 'map connections'. Inputs and Outputs follow. Nodetype: ", node_type)
        print(f"Input count: {len(inputs)}")
        print(f"Output count: {len(outputs)}")
        for sock in inputs:
            print(f"Input sock: {sock}")
        for sock in outputs:
            print(f"Output sock: {sock}")

    if node_id not in global_socket_map:
        global_socket_map[node_id] = {}

    for socket_id, socket in inputs.items():
        global_socket_map[node_id][socket_id] = socket
    for socket_id, socket in outputs.items():
        global_socket_map[node_id][socket_id] = socket

    if node_type in track_nodes:
        print("Mapping done for node_type: ", node_type)

    return global_socket_map

def create_shell_nodegroup(group_name, template_node_data): #----   Is just a hollow placeholder if node not found in native or nodegroup documents

    typename = None
    nodename = None
    for entry in template_node_data:
        debug_print("shell_nodegroups", entry)
        if entry == "Node_Type":
            node_type = template_node_data.get("Node_Type")
            if node_type != "":
                if node_id_labels:
                    typename = group_name + "_" + node_type
                else:
                    typename = node_type

        if entry == "Node_Name":
            node_name = template_node_data.get("Node_Name")
            if node_name != "":
                if node_id_labels:
                    nodename = "[" + group_name + "]" + node_name
                else:
                    nodename = node_name

    if nodename:
        group_name = nodename
    else:
        if typename:
            group_name = typename

    # Create new nodetreeree
    nodegroup = bpy.data.node_groups.new(group_name, 'ShaderNodeTree')
    nodegroup.use_fake_user = False
    nodegroup["label"] = group_name

    group_input = nodegroup.nodes.new('NodeGroupInput')
    group_input.location = (-350, 0)
    group_input.label = "Group Input"

    group_output = nodegroup.nodes.new('NodeGroupOutput')
    group_output.location = (350, 0)
    group_output.label = "Group Output"

    debug_print("shell_nodegroups", f"Have generated the basic shell nodetree for {group_name}")
    def clear_interface_sockets(in_out: str):
        for item in list(nodegroup.interface.items_tree):
            if item.in_out == in_out:
                nodegroup.interface.remove(item)

    clear_interface_sockets('INPUT')
    clear_interface_sockets('OUTPUT')

    # Add interface INPUT sockets
    for conn in template_node_data.get("m_Inputs", {}).get("Connectors", []):
        sock_name = conn.get("Conn_Name") or conn.get("Conn_name_2") or "Input"
        if sock_name and sock_name not in nodegroup.interface.items_tree:
            nodegroup.interface.new_socket(
                name=sock_name,
                in_out='INPUT',
                socket_type='NodeSocketFloat'
            )


    # Add interface OUTPUT sockets
    for conn in template_node_data.get("m_Outputs", {}).get("Connectors", []):
        sock_name = conn.get("Conn_Name") or conn.get("Conn_name_2") or "Output"
        if sock_name and sock_name not in nodegroup.interface.items_tree:
            nodegroup.interface.new_socket(
                name=sock_name,
                in_out='OUTPUT',
                socket_type='NodeSocketFloat'
            )

    group_in = next((n for n in nodegroup.nodes if n.type == "GROUP_INPUT"), None)
    group_out = next((n for n in nodegroup.nodes if n.type == "GROUP_OUTPUT"), None)


    nodegroup.links.new(group_in.outputs[0], group_out.inputs[0])

    return nodegroup

def get_node_sets(template_file_nodes):
    blendernative_entries = []
    test_for_internal_entries = []
    nodegroup_entries = []
    ng_block_node_entries = []
    pattern_entries = []
    optional_keys = [
        "Node_Type", "Blender_type", "Data_Type", "Blend_Type", "Node_Name",
        "Blender_Operation", "d2p1_Attributes", "Location", "Autohide", "Is_NodeGroup",
        "ng_block", "ng_block_role", "ng_block_state", "Parameter", "Is_Pattern"]

    for node_id, node_data in template_file_nodes.items():
        node_entry = {"node_id": node_id}
        for key in optional_keys:
            if key in node_data:
                node_entry[key] = node_data[key]

        if suppress_dead_nodes:
            if "dead_end_node" in node_data or "node_to_skip" in node_data:
                continue
        if "Is_NodeGroup" in node_data:
            test_for_internal_entries.append(node_entry)
        if "ng_block" in node_data:
            ng_block_node_entries.append(node_entry)
            debug_print(["ng_block_setup", "sets_creation"], f"NG block component found: {node_id}")
        elif "Is_Pattern" in node_data:
            debug_print(["pattern", "sets_creation"], f":::::::::::{node_id} found by the pattern")
            pattern_entries.append(node_entry)
        elif "Is_NodeGroup" in node_data:
            nodegroup_entries.append(node_entry)
            debug_print(["nodegroup_setup", "sets_creation"], f"Nodegroup found: {node_id}: is_nodegroup in data.")
        elif "Blender_type" in node_data:
            blendernative_entries.append(node_entry)
            debug_print(["native_nodes", "sets_creation"], f"Native node found: {node_id}")
        else:
            nodegroup_entries.append(node_entry)
            debug_print(["nodegroup_setup", "sets_creation"], f"Not nodegroup or native: {node_id}. Shell nodegroup will be created.")

    return blendernative_entries, nodegroup_entries, ng_block_node_entries, pattern_entries, test_for_internal_entries


def set_reroute_type(node_instance, node_tree, node_type):
    reroute = node_instance

    if node_type == "PassthroughNode_color":
        rgb_node = node_tree.nodes.new("ShaderNodeRGB")
        temp_nodes.add(rgb_node)
        node_tree.links.new(rgb_node.outputs[0], reroute.inputs[0])
        return
    elif node_type == "PassthroughNode_vector":
        vector_node = node_tree.nodes.new("ShaderNodeCombineXYZ")
        temp_nodes.add(vector_node)
        node_tree.links.new(vector_node.outputs[0], reroute.inputs[0])
        return
    else:
        value_node = node_tree.nodes.new("ShaderNodeValue")
        temp_nodes.add(value_node)
        node_tree.links.new(value_node.outputs[0], reroute.inputs[0])

def get_correct_native_nodes(blendernative_entries, node_tree, template_file_nodes, nodegroup_json_data, connections_list):

    native_number = len(blendernative_entries)
    for entry in blendernative_entries:
        node = None
        debug_print("native_nodes", f"Starting new node:")
        node_id = entry.get("node_id")
        node_name = entry.get("Node_Name")
        blender_type = entry.get("Blender_type")
        autohide = entry.get("Autohide")
        op = entry.get("Blender_Operation")
        datatype = entry.get("Data_Type")
        blendtype = entry.get("Blend_Type")
        loc_raw = entry.get("Location", {})
        param_name = entry.get("d2p1_Attributes", {}).get("ParameterName")

        x = loc_raw.get("x", 0.0)
        y = loc_raw.get("y", 0.0)
        x = x*-1
        y = y*-1
        loc = (x, y)

        try:
            debug_print("native_nodes", f"Attempting to create node {node_id}, a {blender_type} node.")

            node = node_tree.nodes.new(blender_type)
            node_instance_map[node_id] = node
            node.location = loc

            if frame_with_id:
                add_frame_with_id(loc, node_id, node_name, node_tree)

            if op and hasattr(node, "operation"):
                valid_ops = [item.identifier for item in node.bl_rna.properties["operation"].enum_items]
                if op in valid_ops:
                    node.operation = op

            if datatype and hasattr(node, "data_type"):
                datas = [item.identifier for item in node.bl_rna.properties["data_type"].enum_items]
                if datatype in datas:
                    node.data_type = datatype

            if blendtype and hasattr(node, "blend_type"):
                blends = [item.identifier for item in node.bl_rna.properties["blend_type"].enum_items]
                if blendtype in blends:
                    node.blend_type = blendtype

            node_data = template_file_nodes[node_id]
            map_socket_ids_to_blender_sockets(node_data, node, connections_list, node_tree, template_file_nodes)

        except Exception as e:
            debug_print(["native_nodes", "errors"], f"[Warning] Could not create node '{blender_type}': {e}")

        if param_name is not None:
            param_label = str(param_name)
            node.label = param_label

        if param_name is None:
            param_label = str(node_name)
            node.label = param_label

        if node_id_labels == True:
            node.label = "[" + node_id + "]" + param_label

        if autohide:
            node.hide = True

        add_values_to_all(node, node_name, blender_type, "native", entry)

        debug_print("native_nodes", f"[NodeCreated] node_id: {node_id} → Blender node name: {node.name}, label: {node.label}, location: {node.location}")
    debug_print("native_nodes", "Leaving get_correct_native_nodes")
    return native_number

def check_sockets_against_expected(test_group, ng_data, node_type, created_groups):

    debug_print(["nodegroup_creation", "sockets"], "Pretending to check sockets. Not actually doing anything, though...")
    #Proxy function.
    #When the migraine passes, check test_group's sockets against those expected in ng_data.
    #If same, True. Else, False.
    return test_group, True


def add_values_to_all(node, node_name, node_type, category, data):
    #category = 'internal', 'native', 'nodegroup'
    exclusions = ['GroupName', 'Parameter', 'ParameterName', 'Location']

    if category == "internal":
        sockets = data.get("default_values", {})
    elif category == "native":
        sockets = data.get("d2p1_Attributes", {})
        if node_type == "ShaderNodeRGB":
            try:
                x_str = sockets.get("X")
                y_str = sockets.get("Y")
                z_str = sockets.get("Z")
                x = float(x_str)
                y = float(y_str)
                z = float(z_str)
                node.outputs[0].default_value = (x, y, z, 1.0)

            except Exception as e:
                debug_print(["native_nodes", "errors"], f"[Error] Failed to set ShaderNodeRGB {node_name} value x {x}, y {y}, z {z}: {e}")
        
        if node_name == "Negate":
            for sock in node.inputs:
                if sock.identifier == "Value_001":
                    sock.default_value = float(-1)            
 
        blendtype = data.get("Blend_Type")
        if blendtype:
            for sock in node.inputs:
                one_val = float(1)
                one_valvec = (1, 1, 1)
                try:
                    if sock.identifier == "Factor_Float":
                        sock.default_value = one_val
                    elif sock.identifier == "Factor_Vector":
                        sock.default_value = one_valvec
                except Exception as e:
                    print(f"Failed to set factor for {node_name} {socket.name}, {socket.identifier}")
            
    for sock_name, val in sockets.items():
        if sock_name not in exclusions:
            if node_type == "ShaderNodeValue":
                if val:
                    try:
                        val = float(val)
                        node.outputs[0].default_value = val
                        debug_print(["nodegroup_creation", "default_values"], f"[Set] ShaderNodeValue {node_name} value set to {val}")
                    except ValueError:
                        debug_print(["native_nodes", "errors"], f"Warning: default value '{val}' is not a valid number.")
                        print(f"Warning: default value '{val}' is not a valid number.")


            else:
                if "smoothstep" in node_name.lower():
                    if sock_name == "Maximum":
                        sock_name = "To Max"
                    if sock_name == "Minimum":
                        sock_name = "To Min"
                socket = find_socket_by_identifier_or_name(node, sock_name, is_input=True)

                if socket and not socket.is_linked and hasattr(socket, "default_value") and not socket.is_unavailable and node.type != "REROUTE":
                    try:
                        if type(val) == str:
                            val = float(val)
                        if type(val) == list:
                            a = val[0]
                            b = val[1]
                            c = val[2]
                            if len(val) == 3:
                                val = Vector((float(a), float(b), float(c)))
                            elif len(val) == 4:
                                d = val[3]
                                val = Vector((float(a), float(b), float(c), float(d)))
                        socket.default_value = val
                    except Exception as e:
                        print(f"[WARN] Failed to set default on {node.name}.{socket.identifier}: {e}")

def internal_node_data(node_def, node, name_to_node, name):

    node_name = node_def.get("name")
    node_type = node_def.get("type")
    location = node_def.get("location", [0, 0])
    operation = node_def.get("operation", None)
    blend_type = node_def.get("blend_type", None)
    data_type = node_def.get("data_type", None)
    label = node_def.get("label")
    param_t_f = node_def.get("param_true_false")
    guid = node_def.get("texture_guid")
    reroute_type = node_def.get("reroute_type")
    autohide = node_def.get("autohide")

    if node_name == "":
        node_name = node_type

    node.name = node_name

    if autohide:
        node.hide = True

    if node.type == "REROUTE":
        if not reroute_type:
            reroute_type = "NodeSocketFloat"
        node.socket_idname = reroute_type

    node.location = location

    if operation and hasattr(node, "operation"):
        valid_ops = [item.identifier for item in node.bl_rna.properties["operation"].enum_items]
        if operation in valid_ops:
            node.operation = operation

    if blend_type and hasattr(node, "blend_type"):
        blends = [item.identifier for item in node.bl_rna.properties["blend_type"].enum_items]
        if blend_type in blends:
            node.blend_type = blend_type

    if data_type and hasattr(node, "data_type"):
        datas = [item.identifier for item in node.bl_rna.properties["data_type"].enum_items]
        if data_type in datas:
            node.data_type = data_type

    name_to_node[node_name] = node

    add_values_to_all(node, node_name, node_type, "internal", node_def)

    if "ShaderNodeTexImage" in node_type:
        if " - " in name:
            _, imagename = name.split(" - ", 1)
            node.label = imagename

            if param_t_f is False:
                node.label = imagename + guid

    if label:
        node.label = label

    return node

def socket_and_link_assignment(ng_data, name_to_node, ng):

    group_input = name_to_node["GroupInput"]
    group_output = name_to_node["GroupOutput"]

    inferred_socket_types = {}  # name: bl_idname

    for link in ng_data.get("links", []):
        if len(link) != 4:
            print("[WARNING]  Link does not contain 4 elements: ", link)
            continue
        from_node, from_sock, to_node, to_sock = link
        # Infer input socket type (GroupInput)
        if from_node == "GroupInput" and to_node in name_to_node:
            target_node = name_to_node[to_node]
            target_socket = find_socket_by_identifier_or_name(target_node, to_sock, is_input=True)
            if target_socket:
                inferred_socket_types[from_sock] = target_socket.bl_idname
        # Infer output socket type (GroupOutput)
        if to_node == "GroupOutput" and from_node in name_to_node:
            source_node = name_to_node[from_node]
            source_socket = find_socket_by_identifier_or_name(source_node, from_sock, is_input=False)
            if source_socket:
                inferred_socket_types[to_sock] = source_socket.bl_idname  #### change these bits to use the socket in the file directly.

    # === Interface socket creation ===
    socket_map = {}
    for direction, in_out, group_node in [
        ("inputs", "INPUT", group_input),
        ("outputs", "OUTPUT", group_output),
    ]:
        socket_defs = ng_data.get("sockets", {}).get(direction, {})
        for sock_data in socket_defs.values():
            sock_name = sock_data.get("socket_name")
            socket_type = sock_data.get("socket_type")
            if socket_type and socket_type != "None" and socket_type is not None:
                sock_type = socket_type

            else:
                if sock_name == "NodeSocketFloatFactor":
                    sock_type = "NodeSocketFloat"
                else:
                    sock_type = inferred_socket_types.get(sock_name, 'NodeSocketFloat')

            if sock_type == "NodeSocketFloatFactor":
                sock_type = "NodeSocketFloat"

            if not sock_type:
                sock_type = "NodeSocketFloat"

            try:
                ng.interface.new_socket(name=sock_name, in_out=in_out, socket_type=sock_type)
                socket_map[sock_name] = (in_out, group_node)
            except Exception as e:
                print(f"Failed to create sockets on nodegroup, socket `{sock_name}`, in_out `{in_out}`, socket type `{sock_type}`")
    # === Create links ===
    for link in ng_data.get("links", []):
        if len(link) != 4:
            continue

        from_node_name, from_sock_id, to_node_name, to_sock_id = link

        from_node = name_to_node.get(from_node_name)
        to_node = name_to_node.get(to_node_name)

        if not from_node or not to_node:
            print(f"[Warning] Missing node in link: {link}; from_node = {from_node}, to_node = {to_node}")
            continue

        from_socket = find_socket_by_identifier_or_name(from_node, from_sock_id, is_input=False)
        to_socket = find_socket_by_identifier_or_name(to_node, to_sock_id, is_input=True)

        if not from_socket or not to_socket:
            if not from_socket:
                print("[Warning] No from_socket inside nodegroup for", link)
            else:
                print("[Warning] No to_socket inside nodegroup for ", link)
        try:
            ng.links.new(from_socket, to_socket)
        except Exception as e:
            print(f"[Warning] Failed to create link inside nodegroup: {link}: {e}")


def set_up_nodegroups(nodegroup_entries, node_tree, template_file_nodes, nodegroup_json_data, connections_list, template_name, created_groups):

    nodegroup_number = len(nodegroup_entries)
    shortnames = {}
    for nodename in created_groups:
        shortname = nodename.split(".")[0]
        shortnames[shortname] = nodename

    for entry in nodegroup_entries:
        node = None
        node_id = entry.get("node_id")
        node_name = entry.get("Node_Name")
        node_type = entry.get("Node_Type")
        autohide = entry.get("autohide")
        is_pattern = entry.get("Is_Pattern")
        loc_raw = entry.get("Location", {})
        is_native = entry.get("Is_Native")

        if node_type in track_nodes:
            print("TRACKED NODETYPE: Starting nodegroup setup: node id/node_name/node_type/loc_raw",  node_id, node_name, node_type, loc_raw)

        if "ShadowPassSwitchNode" in node_type and any(key in template_name for key in special_template_keys):
            new_type = "ShadowPassSwitchNode_fine"
            print(f"Found a ShadowPassSwitchNode; changed its type: {new_type}")
            node_type = new_type

        if is_pattern:
            debug_print("pattern", f"Pattern found: {node_id}/{node_name} is pattern")
        if is_native:
            debug_print("native_nodes", f"This node, {node_id}, node_type has the native node flag.")
        debug_print("nodegroup_setup", f"Starting new nodegroup entry: {node_id} {node_type}")
        if node_name in node_id:
            if node_name == "":
                is_nodegroup = entry.get("Is_NodeGroup")
            else:
                debug_print("pattern", f"node_name is in node_id: {node_name} / {node_id}")
                is_pattern = True
                is_nodegroup = True
                debug_print("pattern", is_pattern)
        else:
            is_nodegroup = entry.get("Is_NodeGroup")

        if node_id in track_nodes:
            debug_print("track_nodes in set_up_nodegroups", entry)

        if node_name in node_id and node_name != "":
            loc = loc_raw
        elif is_pattern:
            loc = loc_raw
            debug_print("pattern", "is_pattern loc: ", loc)
        elif node_name == "VT_Layers_4ch": ## TEST THIS AGAIN. ## placeholder - doesn't work if I use is_pattern for some reason. # I fixed this once...
            loc = loc_raw
        else:
            loc_raw = entry.get("Location", {})

            x = loc_raw.get("x", 0.0)
            y = loc_raw.get("y", 0.0)
            x = x*-1
            y = y*-1
            loc = (x, y)

        if node_name == "":
            node_name = node_type

        if frame_with_id:
            add_frame_with_id(loc, node_id, node_name, node_tree)

        if node_type == "":
            if node_name != "":
                node_type = node_name
            else:
                node_type = "Node_Type_Missing"
                node_name = "Node_Name_Missing"
                print(f"Missing node; no number, no name. {entry}")

        try:
            if "Texture2DNode" in node_type or "ColorRampTextureNode" in node_type:
                node_name = node_name
            else:
                node_name = node_type

            if is_nodegroup is None or is_nodegroup is False:
                if node_name == nodegroup_json_data.get(node_type):
                    debug_print("nodegroup_setup", f"Nodegroup entry found for {node_name}")
                    is_nodegroup = True
                    node_type = node_name

            if is_nodegroup is None or is_nodegroup is False and node_name not in created_groups:
                node_group = create_shell_nodegroup(node_id, template_file_nodes[node_id])
                debug_print("nodegroup_setup", f"Created shell nodegroup: {node_group}")
                created_groups[node_name] = node_group
            else:
                ng_data = nodegroup_json_data.get(node_type)
                if ng_data:
                    if node_id in track_nodes:
                        debug_print("track_nodes", f"Sending {node_name} / {node_id} to create nodegroup.")

                    short_name = created_groups.get(node_name)
                    if short_name:
                            if node_id in track_nodes:
                                print(f"Tracked node {node_id} found for test group. Name, test_group:", node_name, test_group)
                            node_group = short_name

                    else:
                        if recreate_nodegroups or "Texture2D" in node_type or "VirtualTextureNode" in node_name:  #<-- automatically recreate texture and VT nodegroups
                            if node_name == "":
                                print(f"Why the hell is this node name still blank? Node data:", ng_data)

                            if recreate_nodegroups:
                                debug_print("nodegroup_setup", f"Recreate nodegroups is on. Creating all nodegroups fresh.")
                            
                            if node_name in track_nodes or node_id in track_nodes:
                                print(f"About to start creating nodegroup {node_name}. Created groups(keys) at this point: {created_groups.keys()}")
                            node_group = create_nodegroup_from_ng_data(node_name, node_type, ng_data, entry.get("node_id"), nodegroup_json_data, created_groups)
                            created_groups[node_name] = node_group

                            if "Texture2D" in node_type or "ColorRampTextureNode" in node_type:
                                debug_print("nodegroup_setup", f"Found texture nodegroup; adding to texture_data.")
                                texture_data[node_group] = entry
                                texture_nodegroups.add(node_group)
                        else:
                            test_group = next((ng for ng in bpy.data.node_groups if ng.name == node_type), None)
                            if test_group:
                                check = check_sockets_against_expected(test_group, ng_data, node_type, created_groups)
                                if check:
                                    created_groups[node_name] = test_group
                                    node_group = test_group
                                    debug_print("nodegroup_setup", f"Found node group: {node_group.name}. Using.")
                            else:
                                print("Creating nodegroup fresh from Else: ", node_type)
                                node_group = create_nodegroup_from_ng_data(node_name, node_type, ng_data, entry.get("node_id"), nodegroup_json_data, created_groups)
                                created_groups[node_name] = node_group
                else:
                    node_group = create_shell_nodegroup(node_id, template_file_nodes[node_id])
                    created_groups[node_name] = node_group
            debug_print("nodegroup_setup", f"About to make {entry} an instanced nodegroup")

            node = node_tree.nodes.new("ShaderNodeGroup")
            node.node_tree = node_group
            if autohide:
                node.hide = True
            node.location = loc
            node.name = f"[{node_id}][{node_type}]"
            node.label = f"[{node_id}][{node_type}]"
            node_instance_map[node_id] = node
            node_data = template_file_nodes[node_id]
            if node_id in track_nodes:
                print(f"{node_id}'s data, just before map socket ids to blender sockets: {node_data}")

            map_socket_ids_to_blender_sockets(node_data, node, connections_list, node_tree, template_file_nodes)
            debug_print("nodegroup_setup", f"Recorded nodegroup {node_id} to socket map")

        except Exception as e:
            debug_print(["nodegroup_setup", "errors"], f"[Exception] Failed to instance nodegroup for {node_id}/{node_type}: {e}")
            return
    
    return nodegroup_number

def get_pattern_location(ng_block_node_entries):

    if not ng_block_node_entries:
        return "No Data"

    from collections import defaultdict
    ng_groups = set()
    ng_group_data = {}
    position_sums = defaultdict(lambda: [0.0, 0.0])
    counts = defaultdict(int)

    for entry in ng_block_node_entries:

        loc_raw = entry.get("Location", {})
        x = loc_raw.get("x", 0.0) * -1
        y = loc_raw.get("y", 0.0) * -1
        ng_block = entry.get("ng_block")

        if ng_block not in ng_groups:
            if ng_block == None:
                print("ng_block is none")
            else:
                ng_groups.add(ng_block)

        position_sums[ng_block][0] += x
        position_sums[ng_block][1] += y
        counts[ng_block] += 1

    avg_position = {}

    for ng_block, (sum_x, sum_y) in position_sums.items():
        debug_print("pattern", f"Getting location from the block for {ng_block}")
        count = counts[ng_block]
        if count > 0:
            avg_position[ng_block] = (sum_x / count, sum_y / count)
            ng_group_data["Location"] = avg_position
        else:
            print("Could not get average location for pattern block, using 0,0")
            avg_position[ng_block] = (0.0, 0.0)

    return ng_group_data

def add_default_values_to_ng(node_tree, node_map, nodegroup_entries, nodegroup_json_data, global_socket_map):

    for entry in nodegroup_entries:
        value_dict = {}
        param_keys = []
        node_id = entry["node_id"]
        node_type = entry["Node_Type"]
        instance = node_map.get(node_id)
        params = entry.get("d2p1_Attributes", {})

        for param in params:
            param_keys.append(param)
            for key in param_keys:
                if param == key:
                    value_dict[key] = entry.get("d2p1_Attributes", {}).get(key)

        if instance:
            if instance.inputs:
                for i, sock in enumerate(instance.inputs):
                    if sock.is_linked:
                        continue
                    for socket_data in nodegroup_json_data.get(node_type, {}).get("sockets", {}).get("inputs", {}).values():
                        sock_name = socket_data.get("socket_name")
                        if sock.name == sock_name:
                            sock_type = socket_data.get("socket_type") ## use this
                            val = socket_data.get("default_values")
                            if val:
                                if type(val) == list:
                                    a = val[0]
                                    b = val[1]
                                    c = val[2]
                                    if len(val) == 3:
                                        val = Vector((float(a), float(b), float(c)))
                                    elif len(val) == 4:
                                        d = val[3]
                                        val = Vector((float(a), float(b), float(c), float(d)))
                                    sock.default_value = val
                                else:
                                    sock.default_value = float(val)

                    value = value_dict.get(sock.name)
                    if value:
                        if sock.default_value:
                            debug_print("default_values", f"Existing sock default value: {sock.default_value}")
                        sock.default_value = float(value)
                        debug_print("default_values", f"Found value ( {sock.default_value} ) for {sock.name} in the value_dict for node {node_id}/{node_type}")

def exceptional_nodes(connections_list, template_name, node_tree, nodegroup_entries, blendernative_entries):

    uv_maps_added = set()
    to_socket_map = {conn["to_socket"]: conn for conn in connections_list}

    for node_id, node in node_instance_map.items():
        if node.type != "GROUP":
            if "_" in node_id:
                debug_print("nodegroup_setup", "Node ID with underscore: ====================------------------> ", node_id)
                for entry in blendernative_entries:
                    debug_print("native_nodes", f"Starting new node:")
                    temp_node_id = entry.get("node_id")
                    if temp_node_id == node_id:
                        default_vals = entry.get("d2p1_Attributes", {}).get("default_values")
                        if default_vals:
                            if len(default_vals) == 1:
                                socket, val = next(iter(default_vals.items()))
                                for i, sock in enumerate(node.inputs):
                                    if sock.identifier == socket:
                                        for i, value in enumerate(val):
                                            if i == 0:
                                                a = float(value)
                                            if i == 1:
                                                b = float(value)
                                            if i == 2:
                                                c = float(value)
                                        val = a, b, c
                                        sock.default_value = val

        if node.type == "GROUP":
            for sock in node.inputs:
                if "_W" in sock.name:
                    w_input_sock = sock
                    primary_sock_name = sock.name.replace("_W", "")
                    if primary_sock_name:
                        for sock in node.inputs:
                            if sock.name == primary_sock_name:
                                print("Found primary socket for _w variant: ", primary_sock_name)
                                primary_sock = sock
                                if primary_sock.is_linked:
                                    link = primary_sock.links[0]
                                    primary_fromsock_name = link.from_socket.name
                                    for sock in link.from_node.outputs:
                                        if sock.name == str(primary_fromsock_name) + "_W":
                                            w_output_sock = sock
                                            if w_output_sock and not w_output_sock.is_linked:
                                                node_tree.links.new(w_input_sock, w_output_sock)
                    else:
                        print("No primary socket name found to match with _W socket. Found sockets: ", list(node.inputs))

        for sock in node.inputs:
            if node in uv_maps_added:
                break
            if sock.name == "UV":
                for socket_id, socket in global_socket_map[node_id].items():
                    if node_id in uv_maps_added:
                        break
                    if sock == socket:
                        conn = to_socket_map.get(socket_id)
                        if conn:
                            break

                    loc = node.location
                    offset = Vector((-200.0, 0.0))
                    uv_map_loc = loc + offset

                    uv_node = node_tree.nodes.new(type="ShaderNodeUVMap")
                    uv_node.hide = True
                    uv_node.location = uv_map_loc
                    uv_out = uv_node.outputs[0]
                    node_tree.links.new(uv_out, sock)
                    uv_maps_added.add(node_id)

    debug_print("UV_maps", f"Added {len(uv_maps_added)} UV Map nodes to the material.")

    for entry in nodegroup_entries:
        entry_node_id = entry.get("node_id")
        nodetype = entry.get("Node_Type")
        nodename = entry.get("Node_Name")

        u_tile = entry.get("d2p1_Attributes", {}).get("UTiling")
        if u_tile:
            UTiling = float(u_tile)
            v_tile = entry.get("d2p1_Attributes", {}).get("VTiling")
            VTiling = float(v_tile)
            uv_index = entry.get("d2p1_Attributes", {}).get("UVIndex")

            if nodetype == "UVNode_vector" and u_tile:
                for node_id, node in node_instance_map.items():
                    if node_id == entry_node_id:
                        for i, sock in enumerate(node.inputs):
                            if sock.name == "UTiling":
                                sock.default_value = UTiling
                            if sock.name == "VTiling":
                                sock.default_value = VTiling
                            if uv_index != "0":
                                idx = int(uv_index)
                                if sock.is_linked:
                                    other_node = sock.links[0].from_node
                                    if other_node.type == "UVMAP":
                                        obj = bpy.context.active_object
                                        debug_print("UV_maps", f"uv layers: {obj.data.uv_layers}")
                                        uv_map_names = [uv.name for uv in obj.data.uv_layers]
                                        debug_print("UV_maps", f"UV map names: {uv_map_names}")
                                        if uv_map_names:
                                            if len(obj.data.uv_layers) == 1: ## just exists so that if using an object that doesn't have the required maps, it defaults to 0 instead of erroring.
                                                idx = 0
                                                debug_print("UV_maps", "Only one UV map available: setting to UV Layer 0.")
                                            other_node.uv_map = uv_map_names[idx]

                            if uv_index:
                                idx = int(uv_index)
                                if sock.is_linked and sock.links[0].from_node.type == "UVMAP":
                                    other_node = sock.links[0].from_node
                                    debug_print("UV_maps", f"Adding frame to UV map with index {idx}")
                                    location = other_node.location
                                    frame = node_tree.nodes.new("NodeFrame")  # <---- "bl_idname" for new nodes.
                                    frame.height = 130
                                    frame.width = 100
                                    offset = Vector((25.0, +40.0))
                                    frame.location = location + offset
                                    frame.label = "Index_" + str(idx)
                                    frame.use_custom_color = True
                                    frame.color = (0.424043, 0.212141, 0.253039)
                                    frame.label_size = 18

        if nodetype == "ComponentMaskNode_W":
            mask_w_instance = node_instance_map.get(entry_node_id)

            if mask_w_instance is not None:
                for sock in mask_w_instance.inputs:
                    if sock.is_linked:
                        link = sock.links[0]
                        sockname = link.from_socket.name

                        def resolve_until_non_reroute(link):
                            """Follow reroutes backwards until a non-reroute node is found.
                            Returns (node, socket)."""
                            from_node = link.from_node
                            from_socket = link.from_socket

                            while from_node.type == "REROUTE":
                                if not from_node.inputs[0].is_linked:
                                    return None, None
                                link = from_node.inputs[0].links[0]
                                from_node = link.from_node
                                from_socket = link.from_socket

                            return from_node, from_socket

                        from_node, from_socket = resolve_until_non_reroute(link)

                        if from_node is None:
                            print("Dead reroute chain, nothing found")
                        else:
                            debug_print("W_redirect", f"Resolved upstream node: {from_node.name}, socket: {from_socket.name}")
                            sockname = from_socket.name
                            for output_socket in from_node.outputs:
                                sockname_options = ["_Alpha", "W", "_W", "A", "_A"]
                                for option in sockname_options:
                                    if output_socket.name == sockname + option:
                                        debug_print("W_redirect", f"Found an output sock with the {option} suffix: {output_socket.name}")
                                        try:
                                            node_tree.links.new(output_socket, sock)
                                        except Exception as e:
                                            debug_print("W_redirect", f"Failed to connect with alpha variant socket because {e}")
            else:
                debug_print("W_redirect", "not w_mask_node.")

def generate_pattern_nodegroup(pattern_entries, ng_group_data):

    pattern_node_entries = []
    for entry in pattern_entries:
        id = entry["node_id"]
        type = entry["Node_Name"]
        location = ng_group_data["Location"][id]

        node_entry = {
            "node_id": id,
            "Node_Name": type,
            "Node_Type": type,
            "Location": location,
            "autohide": False,
            "is_pattern": True
        }
        pattern_node_entries.append(node_entry)
    return pattern_node_entries

def log_missing_node(node_data):

    log_path = os.path.join(localpath + "\\missing_nodes_from_template_gen.json")
    if os.path.exists(log_path):
        with open(log_path, "r") as f:
            try:
                existing_data = json.load(f)
            except json.JSONDecodeError:
                existing_data = []
    else:
        existing_data = []

    existing_types = {entry.get("Node_Type") for entry in existing_data}
    existing_ids = {entry.get("node_id") for entry in existing_data}
    should_log = False
    node_type = node_data.get("Node_Type")
    node_id = node_data.get("node_id")

    if node_type == "":
        if node_id not in existing_ids:
            print("No Node_Type found but new ID {node_id}. Recording anyway:")
            should_log = True
        else:
            print(f"Nodetype blank, but ID {node_id} is in existing IDs; skipping.")
    elif node_type not in existing_types:
        print("Logged missing node:", node_type)
        should_log = True

    if should_log:
        existing_data.append(node_data)
        with open(log_path, "w") as f:
            json.dump(existing_data, f, indent=2)
        print("Logged missing node:", node_data["Node_Type"])

def find_socket_by_identifier_or_name(node, identifier_or_name, is_input=True):
    sockets = node.inputs if is_input else node.outputs
    for s in sockets:
        if s.identifier == identifier_or_name or s.name == identifier_or_name:
            return s
    return None
    
def create_internal_nodegroup_from_ng_data(name, ng_data, nodegroup_json_data, created_groups):

    try:
        ng_name = name.replace('.', '_').replace(' ', '_')

        ng = bpy.data.node_groups.new(ng_name, 'ShaderNodeTree')

        # === Color tag ===
        colour_str = ng_data.get("colour", "") or ng_data.get("color", "")
        if colour_str:
            colour_key = colour_str.strip().lower()
            try:
                ng.color_tag = colour_str
            except:
                ng.color_tag = COLOR_NAME_TO_TAG.get(colour_key, "NONE")
    
        # === Custom props ===
        autohide = ng_data.get("autohide", False)
        ng["autohide"] = autohide
        
        # === Group input/output nodes ===
        group_input = ng.nodes.new('NodeGroupInput')
        group_output = ng.nodes.new('NodeGroupOutput')

        # === Internal node creation ===
        node_defs = ng_data.get("nodes", [])
        name_to_node = {}
        for node_def in node_defs:
            node_name = node_def.get("name")
            node_type = node_def.get("type")
            #print(node_name, node_type)

            if node_type == "ShaderNodeGroup":
                shortname = node_name.split(".")[0]
                try:                
                    testnode = next((name for name in created_groups if name == shortname), None)
                    if testnode:
                        node = ng.nodes.new(type=node_type)
                        node.node_tree = created_groups.get(shortname)
                        node = internal_node_data(node_def, node, name_to_node, name)
                    else:
                        #print(f"Internal nodegroup (`{node_name}`) has internal nodegroup. Attempting to recurse.")
                        nodegroup_entry = nodegroup_json_data.get(shortname)
                        internal_group = create_internal_nodegroup_from_ng_data(shortname, nodegroup_entry, nodegroup_json_data, created_groups)
                        node = ng.nodes.new(type=node_type)
                        node.node_tree = internal_group
                        created_groups[node_name] = internal_group
                        node = internal_node_data(node_def, node, name_to_node, name)

                except Exception as e:
                    print(f"Failed to create internal nodegroup inside internal nodegroup: {node_name} inside {ng_name}:    {e}")
            else:
                try:
                    node = ng.nodes.new(type=node_type)
                    node = internal_node_data(node_def, node, name_to_node, name)
               
                except Exception as e:
                    print(f"[Warning] Failed to create internal node {ng_name}: {e}")

        # Center nodes around (0, 0) in the node group
        if name_to_node:
            xs = [node.location.x for node in name_to_node.values()]
            ys = [node.location.y for node in name_to_node.values()]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)

            center_x = (min_x + max_x) / 2
            center_y = (min_y + max_y) / 2

            # Offset all internal nodes to center them at (0, 0)
            for node in name_to_node.values():
                node.location.x -= center_x
                node.location.y -= center_y

            group_input.location = (-200 - (max_x - center_x), 0)
            group_output.location = (200 + (max_x - center_x), 0)
        else:
            group_input.location = (-500, 0)
            group_output.location = (500, 0)

        # Add GroupInput and GroupOutput to node lookup map
        name_to_node["GroupInput"] = group_input
        name_to_node["GroupOutput"] = group_output

        #print(f"About to send {name} to socket and link assignment.")
        socket_and_link_assignment(ng_data, name_to_node, ng)

    except Exception as e:
        print(f"[Warning] Failed to create internal nodegroup {ng_name}: {e}")

    return ng

def create_nodegroup_from_ng_data(name, key_node_type, ng_data, node_id, nodegroup_json_data, created_groups):

    if node_id_labels == True:
        ng_name = "[" + node_id + "]" + name
    elif name == "":
        ng_name = key_node_type
    else:
        ng_name = name

    debug_print("nodegroup_creation", f"Creating {ng_name}")
    node_group = bpy.data.node_groups.new(ng_name, 'ShaderNodeTree')

    # === Color tag ===
    colour_str = ng_data.get("colour", "") or ng_data.get("color", "")
    if colour_str:
        colour_key = colour_str.strip().lower()
        try:
            node_group.color_tag = colour_str
        except:
            node_group.color_tag = COLOR_NAME_TO_TAG.get(colour_key, "NONE")

    # === Group input/output nodes ===
    group_input = node_group.nodes.new('NodeGroupInput')
    group_output = node_group.nodes.new('NodeGroupOutput')
    # === Internal node creation ===
    node_defs = ng_data.get("nodes", [])
    name_to_node = {}
    for node_def in node_defs:
        node_type = node_def.get("type")
        node_name = node_def.get("name")
        try:
            if node_type == "ShaderNodeGroup":
                if key_node_type in track_nodes or node_id in track_nodes:
                    print("nodegroup inside a tracked node: ", node_type, node_name)
                shortname = node_name.split(".")[0]
                testnode = next((name for name in created_groups if name == shortname), None)
                if testnode:
                    node = node_group.nodes.new(type=node_type)
                    node.node_tree = created_groups.get(shortname)
                    node = internal_node_data(node_def, node, name_to_node, name)
                else:
                    #print(f"Internal nodegroup (`{node_name}`) has internal nodegroup. Attempting to recurse.")
                    nodegroup_entry = nodegroup_json_data.get(node_name)
                    try:
                        internal_group = create_internal_nodegroup_from_ng_data(node_name, nodegroup_entry, nodegroup_json_data, created_groups)
                        node = node_group.nodes.new(type=node_type)
                        node.node_tree = internal_group
                        created_groups[node_name] = internal_group
                        node = internal_node_data(node_def, node, name_to_node, name)
                    except Exception as e:
                        print(f"Failed to create internal nodegroup: {e}")
            else:
                node = node_group.nodes.new(type=node_type)
                node = internal_node_data(node_def, node, name_to_node, name)
            if node_id in track_nodes:
                print("Tracked node inside nodegroup: ", node)
        except Exception as e:
            debug_print(["nodegroup_creation", "errors"], f"[Warning] Failed to create node {node_name}: {e}")

    if name_to_node:
        xs = [node.location.x for node in name_to_node.values()]
        ys = [node.location.y for node in name_to_node.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        center_x = (min_x + max_x) / 2
        center_y = (min_y + max_y) / 2

        for node in name_to_node.values():
            node.location.x -= center_x
            node.location.y -= center_y

        group_input.location = (-200 - (max_x - center_x), 0)
        group_output.location = (200 + (max_x - center_x), 0)
    else:
        group_input.location = (-500, 0)
        group_output.location = (500, 0)

    name_to_node["GroupInput"] = group_input
    name_to_node["GroupOutput"] = group_output

    if node_id in track_nodes or name in track_nodes:
        print(f"{node_id}, {name} is going to socket and link assignment")

    socket_and_link_assignment(ng_data, name_to_node, node_group)

    return node_group

def add_images_to_texture_nodegroups(texture_nodegroups, texture_data, mat):

    """
    {'node_id': '84', 'Node_Type': 'Texture2DNode_color',
    'Node_Name': 'Texture2D - SKIN_Shared_Dirt_Body_MSK',
     'd2p1_Attributes': {'Parameter': 'false', 'IgnoreTexelDensity': 'false',
     'IsLuminance': 'false', 'MipLevel': '-1', 'TextureAddressMode': 'Wrap', 'TextureCompression': 'Default',
     'TextureFilterOverride': 'Default', 'TextureGUID': '7c850182-9bbc-bdee-22f1-706d81d4d2cb'},
    'Location': {'x': 9070.98, 'y': -3002.44}, 'Is_NodeGroup': True}
    """
    tex_number = len(texture_nodegroups)
    for nodegroup in texture_nodegroups:

        uuid = texture_data[nodegroup]["d2p1_Attributes"].get("TextureGUID", "")
        node_name = texture_data[nodegroup]["Node_Name"]

        if uuid:
            conn = sqlite3.connect(SQLITE_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT LocalPath, SRGB, Template FROM Textures WHERE UUID = ?", (uuid,))
            found_texture = cursor.fetchone()

            if found_texture:
                print("Found texture.")
                local_path, srgb_raw, label = found_texture
                srgb_flag = str(srgb_raw).strip().lower() == "true"
                color_space = "sRGB" if srgb_flag else "Non-Color"
                node = next((n for n in nodegroup.nodes if n.type == "TEX_IMAGE"), None)

                if "F:" in local_path:
                    local_path = local_path.replace("F:", "D:") #FIXME (or really just update the DB. Or leave the drive off the locations entirely and just let me prefix with the folder location. That'd be a better bet...)
                    print("Replaced localpath with D:")
                    
                if node:
                    print("there is node.")
                    old_node = node ## I have to re-fix this. Lost the revision in the great unicode disaster.

                if node.image:
                    node.image = node.image.copy()

                img = bpy.data.images.load(local_path, check_existing=True)

                if not img:
                    debug_print("image_textures", f"No image found from `{local_path}` for {node_name}.")
                else:
                    node.image = img
                    node.image.colorspace_settings.name = color_space
                    debug_print("image_textures", f"  [OK] Set Image '{label}' = {os.path.basename(local_path)} ({color_space})")
                    print(f"Node image after: {node.image}")
        else:
            print("INFO: NO UUID FOUND.")

        instances = []

        for node in mat.node_tree.nodes:
            if node.type == 'GROUP' and node.node_tree == nodegroup:
                instances.append(node)

    return tex_number

def build_connections_list(connections_json):

    connections_list = []
    for conn_id, conn_data in connections_json.items():
        connections_list.append({
            "connection_id": conn_id,
            "from_socket": conn_data.get("From_Socket"),
            "to_socket": conn_data.get("To_Socket"),
        })

    debug_print("links", "Returning connections list.")
    return connections_list

# === Create master material and attach ===
def create_material_and_instance(template_name, blendernative_entries, nodegroup_entries, ng_block_node_entries, pattern_entries, template_file_nodes, nodegroup_json_data, connections_list, connections_json, test_for_internal_entries):

    ng_group_data = {}
    created_groups = {}
    obj = bpy.context.active_object

    if not obj or obj.type != 'MESH':
        raise RuntimeError("Select a mesh object")

    obj = bpy.context.active_object

    mat = bpy.data.materials.get(template_name)
    if not mat:
        mat = bpy.data.materials.new(template_name)
        mat.use_nodes = True
        obj.data.materials.append(mat)

    node_tree = mat.node_tree
        # FULL CLEAR
    node_tree.nodes.clear()
    node_tree.links.clear()
    obj.active_material = mat

    native_number = get_correct_native_nodes(blendernative_entries, node_tree, template_file_nodes, nodegroup_json_data, connections_list)
    print(f"[STATUS]  Finished getting {native_number} native nodes.")
    nodegroup_number = set_up_nodegroups(nodegroup_entries, node_tree, template_file_nodes, nodegroup_json_data, connections_list, template_name, created_groups)
    print(f"[STATUS]  Finished setting up {nodegroup_number} nodegroups.")
    if texture_nodegroups:
        tex_number = add_images_to_texture_nodegroups(texture_nodegroups, texture_data, mat)
        print(f"[STATUS]  Added images to {tex_number} texture nodegroups")
    ng_group_data = get_pattern_location(ng_block_node_entries)
    if ng_group_data != "No Data":
        print("[STATUS]  Got pattern location, about to generate nodegroup for the the Pattern.")
        pattern_node_entries = generate_pattern_nodegroup(pattern_entries, ng_group_data)
        print("[STATUS]  Done getting pattern node entries")
        pattern_number = set_up_nodegroups(pattern_node_entries, node_tree, template_file_nodes, nodegroup_json_data, connections_list, template_name, created_groups) # run again with contained node locations already found
        print(f"[STATUS]  Finished setting up {pattern_number} pattern nodegroups.")
    missed_sockets, links_number = create_blender_links(node_tree, connections_list, global_socket_map)
    print(f"[STATUS]  Finished creating {links_number} links")
    add_default_values_to_ng(node_tree, node_instance_map, nodegroup_entries, nodegroup_json_data, global_socket_map)
    print("[STATUS]  Added default vals to nodegroups")
    return node_tree, missed_sockets, mat

def create_blender_links(master_tree, connections_list, global_socket_map):

    missed_sockets = []
    socket_to_node = {
        socket_id: node_id
        for node_id, sockets in global_socket_map.items()
        for socket_id in sockets
    }

    links_number = len(connections_list)
    for conn in connections_list:
        from_sid = conn["from_socket"]
        to_sid = conn["to_socket"]

        from_nid = socket_to_node.get(from_sid)
        to_nid = socket_to_node.get(to_sid)
        if not from_nid or not to_nid:
            debug_print("sockets", "Socket is not from_nid or to_nid")
            continue

        try:
            if from_nid in track_nodes:
                print(f"Tracked node {from_nid} has just arrived in 'create_blender_links'. Outputs follow.")
                print(f"global_socket_map[from_nid]: {global_socket_map[from_nid]}. Conn: {conn}")
                for sock in global_socket_map[from_nid].get(from_sid):
                    print(f"Output sock: {sock}")
            if to_nid in track_nodes:
                print(f"Tracked node {to_nid} has just arrived in 'create_blender_links'. Inputs follow.")
                print(f"global_socket_map[to_nid]: {global_socket_map[to_nid]}. Conn: {conn}")
                for sock in global_socket_map[to_nid].get(to_sid):
                    print(f"Input sock: {sock}")

        except Exception as e:
            print(f"Failed to print socket data for tracked node: {e}. [link: {conn}]")

        from_socket = global_socket_map[from_nid].get(from_sid)
        to_socket = global_socket_map[to_nid].get(to_sid)

        if not from_socket or not to_socket:
            debug_print("sockets", f"from socket or to socket missing for from_socket_id or to_socket_id on nodes: (fromnode: `{from_nid}`, fromsock: `{from_sid}`, tonode: `{to_nid}`, tosock: `{to_sid}`)")
            if not from_socket:
                debug_print("sockets", f"From socket missing: Not in global socket map for node id/sock id. Node id: `{from_nid}`, sock id: `{from_sid}`, sock name: `{from_socket}`")
            continue
        try:
            master_tree.links.new(from_socket, to_socket)
        except Exception as e:
            add_frame("failed_in_create_links", from_nid, from_sid, "output_socket", conn, e, connections_list, master_tree, global_socket_map)

        actual_link_exists = any(
            l.from_socket == from_socket and l.to_socket == to_socket
            for l in master_tree.links
        )
        if not actual_link_exists:
            try:
                debug_print("sockets", f"[Warning] Link did NOT register in Blender: {from_nid}:{from_sid} ({from_socket.name}) ({from_socket.type}) > {to_nid}:{to_sid} ({to_socket.name}, ({to_socket.type}))")
                missed_sockets.append(tuple((from_nid, from_sid, to_nid, to_sid)))
                add_frame("failed_in_create_links_actual_links", from_nid, from_sid, "output_socket", conn, None, connections_list, master_tree, global_socket_map)
            except Exception as e:
                print(f"Failed to print that no actual link exists: {e}")

    return missed_sockets, links_number

def remove_temp_nodes(node, node_tree, temp_nodes):
    for node in temp_nodes:
        node_tree.nodes.remove(node)
    temp_nodes.clear()
    
def try_failed_links_again(node_tree, missed_sockets, global_socket_map):
    #This mostly exists because reroutes change when their type changes, and all this mess was to fix that. It worked, but god was it a painful afternoon.
    socket_identifiers = {}
    node_entity = None
    node_name_dict = {}

    for node_id, sockets in global_socket_map.items():
        socket_identifiers[node_id] = {}
        for socket_id, socket in sockets.items():
            if socket:
                try:
                    if socket.identifier:
                        if socket.identifier == "" or socket.identifier == None:
                            socket_identifiers[node_id][socket_id] = socket.name
                        else:
                            socket_identifiers[node_id][socket_id] = socket.identifier
                    else:
                        socket_identifiers[node_id][socket_id] = socket.name
                except:
                    socket_identifiers[node_id][socket_id] = socket.name
                node_entity = socket.node
                node_name = node_entity.name
                node = node_tree.nodes.get(node_name)
                node_name_dict[socket_id] = node.name
            else:
                debug_print("sockets", f"Sockets for {node_id} do not exist.")
                add_frame("sockets_dont_exist", node_id, socket_id, None, None, None, None, node_tree, global_socket_map)

    for from_nid, from_sid, to_nid, to_sid in missed_sockets:
        from_sock_id = None
        to_sock_id = None

        to_nodename = node_name_dict[to_sid]
        from_nodename = node_name_dict[from_sid]

        from_node = node_tree.nodes.get(from_nodename)
        to_node = node_tree.nodes.get(to_nodename)

        to_sock_id = socket_identifiers[to_nid][to_sid]
        from_sock_id = socket_identifiers[from_nid][from_sid]

        if to_nid in socket_identifiers and to_sid in socket_identifiers[to_nid]:
            to_sock_id = socket_identifiers[to_nid][to_sid]
        if from_nid in socket_identifiers and from_sid in socket_identifiers[from_nid]:
            from_sock_id = socket_identifiers[from_nid][from_sid]
        else:
            debug_print("sockets", f"No to_sid {to_sid} in socket identifiers for node {to_nid}")

        if to_sock_id:
            for s in to_node.inputs:
                if s.identifier == to_sock_id:
                    to_socket = s
                    break

        if from_sock_id:
            for s in from_node.outputs:
                if s.identifier == from_sock_id:
                    from_socket = s
                    break

        try:
            node_tree.links.new(from_socket, to_socket)
        except Exception as e:
            #print(f"Failed to connect: {from_nid}:{from_sock_id} → {to_nid}:{to_sock_id} because {e}")
            debug_print("errors", f"Failed to connect: {from_nid}:{from_sid} → {to_nid}:{to_sid} because {e}")
            link = [from_nid, from_sid, to_nid, to_sid]
            add_frame("failed_again_to_connect_failed_links", from_nid, from_sid, "output_socket", link, e, None, node_tree, global_socket_map)

    mat_output = None
    for node in node_tree.nodes:

        if node.name == "Material Output":
            mat_output = node
        if not mat_output or mat_output is None:
            mat_output = node_tree.nodes.new("ShaderNodeOutputMaterial")
        if mat_output:
            matnode = next((n for n in node_tree.nodes if n.type == 'GROUP' and n.node_tree and "MaterialNode" in n.name), None)
            if not matnode:
                debug_print("errors", "No materialnode found...")
            else:
                matnode_location = matnode.location
                mat_output.location = matnode_location + Vector((250.0, 0.0))
                node_tree.links.new(matnode.outputs[0], mat_output.inputs[0])
        else:
            print("Material Output not existing or creating. Look into this...")

def run(template_data):

    from datetime import date
    starttime = datetime.now()
    startdate = date.today()
    print("\n" * 2)
    print(" " * 13 + "="*40)
    print(f"  === Template generation started at {starttime} ===")
    print(" " * 17 + "="*32 + "\n")

    if not template_data:
        MAIN_JSON_PATH = r"C:\Users\Gabriel\Documents\_PROJECTS\DIGITAL\BG3_LSMG\BG3_Material_+_Template_Generator\lsmg_outputs\stage_5_tmp_CHAR_Skin_Head_v3.json"
        template_name = "CHAR_Skin_Head_test"
        print(f"Running directly: using hardcoded input JSON. Input JSON path: {MAIN_JSON_PATH}, template name: {template_name}")
    else:
        template_name, MAIN_JSON_PATH = get_template_name(template_data)

    if template_name == None or MAIN_JSON_PATH == None:
        print("[ERROR]  No template name or template JSON path; ending early.")
        return None
    post_file_generation_time = datetime.now()

    # === LOAD JSON NODES ===
    try:
        with open(MAIN_JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            template_file_nodes = data.get("Nodes", {})
            connections = data.get("Connections", {})
    except Exception as e:
        print("Error trying to load main JSON file:", e)

    try:
        with open(NODEGROUP_JSON_PATH, 'r', encoding='utf-8') as f:
            nodegroup_json_data = json.load(f)
    except Exception as e:
        print("Error trying to load nodegroup JSON file:", e)

    print()
    print(f"Starting template generation... \n       _______________")
    print("\n")
    connections_list = build_connections_list(data.get("Connections", {}))
    if remove_existing_nodegroups == True:
        clear_all_ng_from_file()
    blendernative_entries, nodegroup_entries, ng_block_node_entries, pattern_entries, test_for_internal_entries = get_node_sets(template_file_nodes)
    node_tree, missed_sockets, material = create_material_and_instance(template_name, blendernative_entries, nodegroup_entries, ng_block_node_entries, pattern_entries, template_file_nodes, nodegroup_json_data, connections_list, connections, test_for_internal_entries)
    try_failed_links_again(node_tree, missed_sockets, global_socket_map)
    exceptional_nodes(connections_list, template_name, node_tree, nodegroup_entries, blendernative_entries)
    remove_temp_nodes(node_instance_map, node_tree, temp_nodes)
    
    if not no_frames:
        ## Why is this dependent on no_frames?
        retest_connections_from_connection_list(connections_list, node_tree, global_socket_map)
    
    endtime = datetime.now()
    print()
    print(f"=== Template generation completed at {endtime} ===")
    print()

    start_sec_microsec = str(f"{starttime.second}.{starttime.microsecond}")
    end_sec_microsec = str(f"{endtime.second}.{endtime.microsecond}")
    total_microsec = float(end_sec_microsec) - float(start_sec_microsec)
    rounded_microsec = round(total_microsec, 3)
    total_min = endtime.minute - starttime.minute

    tempfile_microsec = str(f"{post_file_generation_time.second}.{post_file_generation_time.microsecond}")
    filegen_microsec = float(tempfile_microsec) - float(start_sec_microsec)
    filegen_rounded_microsec = round(filegen_microsec, 3)
    filegen_min = post_file_generation_time.minute - starttime.minute

    print(f"  Template Generation in full took {total_min} minutes and {rounded_microsec} seconds to complete.")
    print(f"  File generation alone took {filegen_min} minutes and {filegen_rounded_microsec} seconds to complete.")
    print(" ")
    runtime = str(f"{total_min}m.{rounded_microsec}s")
    filegen_dur = str(f"{filegen_min}m.{filegen_rounded_microsec}s")
    csv_output_dict.update({"total_runtime":runtime, "filegen_runtime": filegen_dur, "notes": csv_notes, "startdate": startdate})

    def append_dict_to_csv(csv_path, data: dict):
        import csv
        file_exists = os.path.isfile(csv_path)

        with open(csv_path, mode='a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=data.keys())

            if not file_exists:
                writer.writeheader()
            writer.writerow(data)

    append_dict_to_csv(csv_path, csv_output_dict)
    return material

# CLI entry point
if __name__ == "__main__":

    try:
        run(None)
    except:
        run(template_data)
