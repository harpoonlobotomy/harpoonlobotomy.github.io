# Written for Blender 4.3 / adapting for 5.2 [26/12/26]
# - harpoonlobotomy


version = 1.02

import bpy
import sqlite3
import re
import os
import sys
from pathlib import Path
from bpy.props import StringProperty, BoolProperty, IntProperty
from bpy.types import Panel
import importlib.util
import argparse
from datetime import datetime
from collections import defaultdict


# === CONFIG ===
SQLITE_PATH = r"C:\Users\Gabriel\Documents\_PROJECTS\DIGITAL\BG3_LSMG\Master_Asset_Database_2027.db"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

DEBUG_GROUPS = {
    "image_textures": False,
    "scalar_params": False,
    "VTs": False,
    "general_setup": True,
    "rgb_params": False,
    "errors": True
}

# === PROPERTY GROUP ===
class BG3_MaterialBuilderProps(bpy.types.PropertyGroup):
    visualbank_name: StringProperty(
        name="VisualBank Name",
        default="DEC_GEN_StuffedHead_Wolf_Rich_A",
        description="VisualBank name"
    )
    object_id_override: StringProperty(name="ObjectID Override", default="")
    material_name_override: StringProperty(name="Mat.Name Override", default="")
    force_new_template_file: BoolProperty(name="Force Template File Creation", default=False)
    start_at_val: IntProperty(name="Start file generation at:", default=1, min=1, max=5)
    force_new_template: BoolProperty(name="Force Template Regeneration", default=False)
    disable_patterns: BoolProperty(name="Disable Patterns", default=False)
    suppress_dead_nodes: BoolProperty(name="Suppress Dead Nodes", default=True)
    new_nodegroups: BoolProperty(name="Recreate Nodegroups", default=False)
    reuse_existing: BoolProperty(name="Reuse Existing Material", default=True)
    force_add_all: BoolProperty(name="Force Add All Parameters", default=False)
    create_missing_nodes: BoolProperty(name="Create Missing Nodes", default=False)
    dry_run: BoolProperty(name="Dry Run (Debug Only)", default=False)
    show_advanced_options: bpy.props.BoolProperty(
        name="Show Advanced Options",
        description="Show or hide advanced material options",
        default=False)
    show_overrides: BoolProperty(name="Show Override Options", default=False)

    # lookup fn
    lookup_string: StringProperty(name="Lookup", default="")
    
    filter_lookup: bpy.props.BoolProperty(
        name="Filter Lookup",
        description="Show or hide advanced lookup options",
        default=False)
        
    accept_partial_words: BoolProperty(name="accept_partial", default=False)
    exclude_mesh: BoolProperty(name="exclude_mesh", default=True)
    find_animation: BoolProperty(name="include_anim", default=False)
    exclude_mesh: BoolProperty(name="exclude_mesh", default=True) # to only import animation + armature [later, lead this into auto-constraining exisiting armature to animation arma. #TODO
    include_creatures: BoolProperty(name="include_creatures", default=True) # y
    include_characters: BoolProperty(name="include_characters", default=True) #y
    include_decorations: BoolProperty(name="include_decorations", default=True) #y
    include_furniture: BoolProperty(name="include_furniture", default=True) #y
    include_buildings: BoolProperty(name="include_buildings", default=True) #y
    include_loot: BoolProperty(name="include_loot", default=True) #y
    include_tools: BoolProperty(name="include_tools", default=True) #y
    include_weapons: BoolProperty(name="include_weapons", default=True) #y
    include_nature: BoolProperty(name="include_nature", default=True) #y
    include_clothing: BoolProperty(name="include_clothing", default=True) #y # also includes accessories etc, anything tied to race/gender 
    include_generic: BoolProperty(name="include_generic", default=True) #y
    include_HLOD: BoolProperty(name="include_HLOD", default=False) #n 
    

#--- Debug prints
def debug_print(groups, *args, **kwargs): #             ---------- debug_print("nodegroup_creation", "Setting up node:")
    if isinstance(groups, str):
        groups = [groups]
    if any(DEBUG_GROUPS.get(g, False) for g in groups):
        print(*args, **kwargs)


#### TEMP FIX FOR DRIVE CHANGE
def fix_drive_letter(filepath):
    
    if not filepath:
        print("no filepath, returning none")
        return
    
    if not isinstance(filepath,str):
        print(f"filepath {filepath} is not a string, can't alter here but probably still needs it. Fix me plz.")
        return filepath
    
    if "F:" in filepath:
        filepath = filepath.replace("F:", "D:")
        print("replaced f with d [fix_drive_letter]")
    
    return filepath


# === lookup functions ===

def start_lookup(context):

    errors = []
# later get obj to use selected skeleton
#    obj = get_object_for_material_application(context, objects_queue, index)

    props = context.scene.bg3_matbuilder_props

    """if not obj:
        print("[ERROR]  No object selected.")
        return None, None
    if obj.type != 'MESH':
        err = "Object {obj.name} is not mesh type."
        print(err)
        errors.append(err)
        return obj.name, errors"""


    # here is where we check what's included and not / convert that into sql requests

    lookup_str=props.lookup_string,
    
    accept_partial = props.accept_partial_words
    print(f"ACCEPT PARTIAL: {accept_partial}")
    # here have to check if either side of the substring within the string is bordered by non-non-word characters
    #right now, does nothing #todo
    
# need to allow for
#    *test*
# where * is anything other than alphanumerics. regex should make it easy, there's a symbol for that, pretty sure. #TODO


    do_search = True
    
    if do_search:
        
        # start with only the first word (may be only one, tis ok), then match other words to matches.
        
        
        print(f" -----  Starting search for {lookup_str}  -----")
        print()
        # === Search for full ObjectID ===
        conn = sqlite3.connect(SQLITE_PATH)
        cursor = conn.cursor()
#        cursor.execute("SELECT Name FROM VisualBanks")
        cursor.execute("SELECT Name FROM VisualBanks WHERE ' ' || LOWER(Name) || ' ' GLOB '*[^a-z]' || LOWER(?) || '[^a-z]*';", 
        (lookup_str[0],)
        )
        candidates = cursor.fetchall()
        conn.close()

        found_id = None
        
        print(f"len(candidates): {len(candidates)}\n\nCandidates:")
        for can in candidates:
            print(can)
        
        
        """
        for (candidate,) in candidates:
            parts = candidate.split(".")
            if len(parts) >= 3 and parts[1] == lookup_str:
                found_id = candidate
                break
        for (candidate,) in candidates:
            if len(parts) >= 3 and parts[0] == lookup_str:
                found_id = candidate
                break"""

        if found_id:
            object_id = found_id
            debug_print("general_setup", f"[INFO]  Found ObjectID: {object_id}")
        else:
            debug_print("general_setup", f"[ERROR]  No matching ObjectID found for name '{lookup_str}'")
            err = "[ERROR]  No matching ObjectID found"
            errors.append(err)

            return lookup_str, errors

    apply_material_from_db(
        obj,
        object_id,
        force_new_template=props.force_new_template,
        force_new_template_file=props.force_new_template_file,
        start_at_val=props.start_at_val,
        disable_patterns=props.disable_patterns,
        suppress_dead_nodes=props.suppress_dead_nodes,
        new_nodegroups=props.new_nodegroups,
        reuse_existing=props.reuse_existing,
        force_add_all=props.force_add_all,
        create_missing_nodes=props.create_missing_nodes,
        dry_run=props.dry_run
    )
    return object_id, errors



    return


#        cursor.execute("""
#            SELECT UUID, Name FROM Materials
#            WHERE UUID IN (
#                SELECT Material_UUID
#                FROM VisualBank_Objects
#                WHERE ObjectID = ?
#            )
#        """, (object_id,))
#        materials = cursor.fetchall()













# === VISUALBANK FUNCTIONS ===
def get_visualbank_data(visualbank_name):
    conn = sqlite3.connect(SQLITE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT UUID, LocalPath FROM VisualBanks WHERE Name = ?
    """, (visualbank_name,))
    result = cursor.fetchone()
    conn.close()
    return {'UUID': result[0], 'LocalPath': fix_drive_letter(result[1])} if result else None

def import_gr2(gr2_path):
    # needs complete rework for Blender 5.+, check if 5.+ collada addon takes the call and/or can be used cli, else look into using convererapp cli (think I tried before and it wasn't possible but idk)

    try:
        gr2_folder = str(Path(gr2_path).parent)
        gr2_filename = Path(gr2_path).name

        if "F:" in gr2_folder.upper():
            print("gr2 folder has f:")
            gr2_folder = gr2_folder.replace("F:", "D:")

        print(f"SENDING REQUEST TO COLLADA: \nfolder: [{gr2_folder}]")

        bpy.ops.import_scene.dos2de_collada('EXEC_DEFAULT', directory=gr2_folder, files=[{"name": gr2_filename}])
    except Exception as e:
        print(f"Failed to import GR2: {e}")

# === MAIN EXECUTION FUNCTION ===
def create_objects_queue(context):

    #TODO set context before setting selected
    selected_objects = set(bpy.context.selected_objects)

    objects_queue = []
    if len(selected_objects) > 1:
        print(f"{len(selected_objects)} selected: can only do one at a time currently.")
    obj_count = len(selected_objects)

    print(f" Object count: {obj_count}.  Objects in queue: ")
    for object in enumerate(selected_objects):
        objects_queue.append(object)
        print(f"  - {object}")

    #deselect all objects here and test again.
    if bpy.context.selected_objects:
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
            #print(f"Deselected {obj}")

    return objects_queue, obj_count

def run_material_application(context, objects_queue, index):

    print("\n" * 1)

    errors = []

    def get_object_for_material_application(context, objects_queue, index):

        for i, object in objects_queue:

            if i == index:
                obj = object
                bpy.context.view_layer.objects.active = obj
                obj.select_set(True)
                return obj
            #else:
                #print("failed because i != index") # turning this off because it 'fails' every object that isn't the current index
        err = "Could not find any selected objects."
        errors.append(err)
            
    obj = get_object_for_material_application(context, objects_queue, index)

    props = context.scene.bg3_matbuilder_props

    if not obj:
        print("[ERROR]  No object selected.")
        return None, None
    if obj.type != 'MESH':
        err = "Object {obj.name} is not mesh type."
        print(err)
        errors.append(err)
        return obj.name, errors


    # === Derive base name ===
    override_name = props.object_id_override.strip()
    mesh_name = re.sub(r"\.\d{3}$", "", override_name if override_name else obj.name)
    material_name = props.material_name_override.strip()


    if material_name:
        print(f" -----  Starting search for material name: {material_name}  -----")
        print()
        ## i have to get this to a comparable state:
        object_id = "//" + material_name
        print(object_id)

    elif mesh_name:
        print(f" -----  Starting search for {mesh_name}  -----")
        print()
        # === Search for full ObjectID ===
        conn = sqlite3.connect(SQLITE_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT ObjectID FROM VisualBank_Objects")
        candidates = cursor.fetchall()
        conn.close()

        found_id = None
        for (candidate,) in candidates:
            parts = candidate.split(".")
            if len(parts) >= 3 and parts[1] == mesh_name:
                found_id = candidate
                break
        for (candidate,) in candidates:
            if len(parts) >= 3 and parts[0] == mesh_name:
                found_id = candidate
                break

        if found_id:
            object_id = found_id
            debug_print("general_setup", f"[INFO]  Found ObjectID: {object_id}")
        else:
            debug_print("general_setup", f"[ERROR]  No matching ObjectID found for name '{mesh_name}'")
            err = "[ERROR]  No matching ObjectID found"
            errors.append(err)

            return obj.name, errors

    apply_material_from_db(
        obj,
        object_id,
        force_new_template=props.force_new_template,
        force_new_template_file=props.force_new_template_file,
        start_at_val=props.start_at_val,
        disable_patterns=props.disable_patterns,
        suppress_dead_nodes=props.suppress_dead_nodes,
        new_nodegroups=props.new_nodegroups,
        reuse_existing=props.reuse_existing,
        force_add_all=props.force_add_all,
        create_missing_nodes=props.create_missing_nodes,
        dry_run=props.dry_run
    )
    return object_id, errors

def template_generator(template_data):

    def is_console_visible():
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        return hwnd != 0 and ctypes.windll.user32.IsWindowVisible(hwnd)
    
    script_path = r"C:\Users\Gabriel\Documents\Git\LSMG_and_MatGen\Scripts\lsmg_parsing\blender_scripts\BLENDER_Temp_Gen.py"

    if not os.path.exists(script_path):
        print("MATGEN is looking for TEMPGEN but cannot find it. Please give change this (line 206, matgen). Closing now.")
        return

    spec = importlib.util.spec_from_file_location("template_module", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if not is_console_visible():
        bpy.ops.wm.console_toggle()

    template_mat = module.run(template_data)
    return template_mat

# === MATERIAL APPLICATION LOGIC ===
def apply_material_from_db(obj, object_id, force_new_template=False, force_new_template_file=False, start_at_val = 1, disable_patterns=False, suppress_dead_nodes=True, new_nodegroups=False, reuse_existing=True, force_add_all=False, create_missing_nodes=False, dry_run=False):

    conn = sqlite3.connect(SQLITE_PATH)
    cursor = conn.cursor()


    if "//" in object_id:
        name = object_id.split("//")[1]
        print(f"  `{object_id}` becomes `{name}`")
        object_id = "None"

    def get_material_starting_data(conn, cursor, obj, object_id):
        debug_print("general_setup", f"[INFO]  Selected object: {obj.name}")
        debug_print("general_setup", f"[INFO]  Using ObjectID: {object_id}")

        cursor.execute("""
            SELECT UUID, Name FROM Materials
            WHERE UUID IN (
                SELECT Material_UUID
                FROM VisualBank_Objects
                WHERE ObjectID = ?
            )
        """, (object_id,))
        materials = cursor.fetchall()

        if not materials:
            print(f"[ERROR]  No materials found for ObjectID '{object_id}'")
            conn.close()
            return

        # Filter out VFX_ if multiple found
        material_uuid, name = materials[0]  
        if len(materials) > 1:
            non_vfx = [m for m in materials if not m[1].startswith("VFX_")]
            if non_vfx:
                material_uuid, name = non_vfx[0]
                debug_print("general_setup", f"[INFO]  More than one material found. Using: {name} [{material_uuid}]")
            else:
                debug_print("general_setup", f"[INFO]  All materials are VFX. Using: {name} [{material_uuid}]")

        cursor.execute("SELECT SourceFile FROM Materials WHERE UUID = ?", (material_uuid,))
        mat_result = cursor.fetchone()

        if not mat_result:
            debug_print("general_setup", f"[ERROR]  No material entry for UUID '{material_uuid}'")
            conn.close()
            mat_result = None
            return mat_result, None

        else:
            debug_print("general_setup", f"     Material result: {mat_result}, name: {name}")
            print()
        template_name = os.path.splitext(os.path.basename(mat_result[0]))[0]
        debug_print("general_setup", f"[INFO]  Template Material Name: {template_name}")

        print(f"     Source file: {mat_result}")
        conn.close()
        return mat_result, template_name, name, material_uuid


    if object_id != "None":
        print()
        sourcefile, template_name, name, material_uuid = get_material_starting_data(conn, cursor, obj, object_id)

    else:
        print(f"Searching database for materials of the name `{name}`...")
        # === Search for Material name ===
        conn = sqlite3.connect(SQLITE_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT UUID, SourceFile FROM Materials WHERE Name = ?", (name,))
        candidates = cursor.fetchall()
        print("Candidates: ")
        print(candidates)
        if not candidates or len(candidates) == 0:
            print("No candidates found for this search.")
            return None, None
        conn.close()
        material_uuid, sourcefile = candidates[0]
        print(f"Material UUID: {material_uuid} // Sourcefile: {sourcefile}")
        template_name = os.path.splitext(os.path.basename(sourcefile[0]))[0]
        print("")
        print(f"Template name: template_name")

    template_data = {
        "template_path": str(sourcefile),
        "template_name": template_name,
        "force_new_template": force_new_template,
        "force_new_template_file": force_new_template_file,
        "start_at_val": start_at_val,
        "disable_patterns": disable_patterns,
        "suppress_dead_nodes": suppress_dead_nodes,
        "recreate_nodegroups": new_nodegroups
    }

    nothing_to_reuse = False

    if reuse_existing and name is not None:
        temp_mat = bpy.data.materials.get(name)
        existing = temp_mat if temp_mat else None
        if existing:
            print(f"[INFO]  Reusing existing material instance '{existing.name}'")
            new_mat = existing
        else:
            nothing_to_reuse = True
    
    def get_mat(template_data):

        template_mat = template_generator(template_data)

        if not template_mat:
            if template_name:
                print(f"[WARN]  Template material '{template_name}' could not be generated.")
            else:
                print(f"[WARN]  Template material '{object_id}' could not be generated.")
            if not force_add_all:
                print("[FALLBACK]  Enabling Force Add All mode.")
                force_add_all = True

        if template_mat:
            print("                  ---------------------------------------------")
            print(f"[STATUS]  New template material generated. Continuing with Material Generation... \n            ---------------------------------------------------------            \n")
            new_mat = template_mat.copy()
            new_mat.name = name
            return new_mat
        
        else:
            new_mat = template_mat.copy() if template_mat else bpy.data.materials.new(name="FallbackMaterial")
            new_mat.name = name
            print("[STATUS]  No template found/generated. Using a blank material to add parameters.")
            return new_mat
    
    if not reuse_existing or nothing_to_reuse == True:
        temp_mat = bpy.data.materials.get(template_name)
        new_mat = get_mat(template_data)

    if dry_run:
        print("[DRY RUN]  Would assign material and apply the following parameters:")
        print(f"[DRY RUN]  Material: {new_mat.name}")
        cursor.execute("SELECT ParameterName, Value FROM Material_ScalarParameters WHERE Material_UUID = ?", (material_uuid,))
        for param, value in cursor.fetchall():
            print(f"[DRY RUN]  Scalar: {param} = {value}")
        cursor.execute("SELECT ParameterName, Texture_UUID FROM Material_Texture2DParameters WHERE Material_UUID = ?", (material_uuid,))
        for param, tex_uuid in cursor.fetchall():
            cursor.execute("SELECT LocalPath FROM Textures WHERE UUID = ?", (tex_uuid,))
            tex_result = cursor.fetchone()
            path = tex_result[0]  if tex_result else "<missing>"
            print(f"[DRY RUN]  Texture: {param} = {path}")
        print("\n[DRY RUN] === Checking Virtual Textures ===")
        cursor.execute("""
            SELECT VirtualTexture_UUID
            FROM Material_VirtualTextureParameters
            WHERE Material_UUID = ?
        """, (material_uuid,))
        vt_results = cursor.fetchall()
        if vt_results:
            for (vt_uuid,) in vt_results:
                print(f"[DRY RUN]  Virtual Texture UUID: {vt_uuid}")
        else:
            print("[DRY RUN]  No virtual texture associated with this material.")
        conn.close()
        return


    if not obj.material_slots:
        obj.data.materials.append(new_mat)
        #print("!---------------- obj.data.materials.append(new_mat)")
    else:
        i = obj.active_material_index
        obj.material_slots[i if 0 <= i < len(obj.material_slots) else 0].material = new_mat
        #print("This else has triggered.")
        #print(obj.material_slots[i if 0 <= i < len(obj.material_slots) else 0].material)

    print(f"[INFO]  Assigned new material '{new_mat.name}' to object '{obj.name}'")

    if reuse_existing and nothing_to_reuse == False:
        print(f"# ------------- MATERIAL APPLICATION FOR {object_id} COMPLETE : Assigned existing material, {new_mat.name} --------------------#")
        return
    new_mat.use_nodes = True
    nodes = new_mat.node_tree.nodes

    # === Node stacking positions ===
    scalar_y = 0
    tex_y = 0
    scalar_x = -600
    tex_x = -300

    conn = sqlite3.connect(SQLITE_PATH)
    cursor = conn.cursor()

    # === SCALAR PARAMS ===
    print("\n[INFO] === Applying Scalar Parameters ===")
    cursor.execute("""
        SELECT ParameterName, Value, Enabled
        FROM Material_ScalarParameters
        WHERE Material_UUID = ?
    """, (material_uuid,))

    for param, value_raw, enabled in cursor.fetchall():
        try:
            value = float(value_raw)
        except:
            debug_print("scalar_params", "errors", f"  [FAIL]  Scalar '{param}' not float: {value_raw}")
            continue
        if enabled == "True":
            node = next((n for n in nodes if n.label == param), None)
            if not node and (force_add_all or create_missing_nodes):
                node = nodes.new(type='ShaderNodeValue')
                node.label = node.name = param
                node.location = (scalar_x, scalar_y)
                scalar_y -= 200
                debug_print("scalar_params", f"  [INFO]  Created missing VALUE node for '{param}'")
            if node:
                if node.type == 'VALUE':
                    node.outputs[0].default_value = value
                    debug_print("scalar_params", f"  [OK]  Set Value '{param}' = {value}")
                elif node.type == 'RGB':
                    node.outputs[0].default_value = (value, value, value, 1)
                    debug_print("scalar_params", f"  [OK]  Set RGB '{param}' = ({value}, {value}, {value})")
                else:
                    debug_print("scalar_params", f"  [WARN]  Node '{param}' is type '{node.type}'")
            else:
                debug_print("scalar_params", f"  [MISS]  Node '{param}' not found")
        else:
            pass
            #print(f"Scalar parameter `{param}` skipped, because it's marked Enabled: False in the database.")


    # === RGB PARAMS ===
    print("\n[INFO] === Applying RGB Parameters ===")
    cursor.execute("""
        SELECT ParameterName, Value, Enabled
        FROM Material_Vector3Parameters
        WHERE Material_UUID = ?
    """, (material_uuid,))

    for param, value_raw, enabled in cursor.fetchall():
        if enabled == "True":
            try:
                value = tuple(float(p) for p in value_raw.strip().split())
                debug_print("RGB_params", f"{value}; enabled? {enabled}")
                if len(value) != 3:
                    raise ValueError(f"Expected 3 components, got {len(value)} in {value_raw}")
            except:
                debug_print("RGB_params", f"  [FAIL]  RGB '{param}' not vector: {value_raw}")
                continue
            node = next((n for n in nodes if n.label == param), None)
    #        tempnode = next((n for n in nodes if node.type == "RGB"), None)# if n.label == param), None)
            debug_print("RGB_params", f"Node found: {node}")
    #        if tempnode.label == param:
    #            node = tempnode
    #        print(f"Found node: {node.label} for {label}")

            if not node and (force_add_all or create_missing_nodes):
                node = nodes.new(type='ShaderNodeValue')
                node.label = node.name = param
                node.location = (scalar_x, scalar_y)
                scalar_y -= 200
                debug_print("RGB_params", f"  [INFO]  Created missing VALUE node for '{param}'")
            if node:
                if node.type == 'RGB':
                    node.outputs[0].default_value = (*value, 1.0)  # RGBA

                    debug_print("RGB_params", f"  [OK]  Set RGB '{param}' = ({value_raw})")
                else:
                    debug_print("RGB_params", f"  [WARN]  Node '{param}' is type '{node.type}'")
            else:
                debug_print("RGB_params", f"  [MISS]  Node '{param}' not found")
        else:
            pass
            #print(f"RGB `{param}` skipped, because it's marked Enabled: False in the database.")

    # === TEXTURE PARAMS ===
    print("\n[INFO] === Applying Texture Parameters ===")
    cursor.execute("""
        SELECT ParameterName, Texture_UUID, GroupName, Enabled
        FROM Material_Texture2DParameters
        WHERE Material_UUID = ?
    """, (material_uuid,))

    print(f"     Material UUID: {material_uuid}.")
    all_tex_results = set()
    unnamed_tex_results = set()
    used_tex_nodes = set()
    used_tex_nodegroups = set()
    disabled_uuids = set()
    #--- adding section here to pre-get the parameters if I can, so that if there is only one unnamed parameter, it can default to an unused texture ng.

    rows = cursor.fetchall()

    #print(list(node.label)

    for param, tex_uuid, groupname, enabled in rows:
        if enabled == "True":
            cursor.execute("SELECT LocalPath, SRGB FROM Textures WHERE UUID = ?", (tex_uuid,))
            tex_result = cursor.fetchone()
            if tex_result:
                all_tex_results.add(tex_result)
                if not param:
                    unnamed_tex_results.add(tex_result)
                    continue
            if not tex_result:
                #print(f"  [MISS]  Texture UUID '{tex_uuid}' not found")
                continue
    debug_print("image_textures", f"All texture results: {len(all_tex_results)}")
    debug_print("image_textures", f"Texture results without parameters: {len(unnamed_tex_results)}")
    tex_result = None
    all_tex_uuids = set()
    enabled_params = set()
    param_to_uuid = {}
    nodegroup_to_uuid = {}
    used_uuids = set()
    index = 0
    ### actual part starts here, don't break this bit.

## -----------------------NEED TO IMPLEMENT THE ENABLED FLAG HERE. NOT ALL PARAMS SHOULD BE UPDATED. ---------## !! ::


    for param, tex_uuid, groupname, enabled in rows:
        #print("Not adding any materials in matgen temporarily. Remove this later.")
        #continue
        all_tex_uuids.add(tex_uuid)
        if enabled == "True":
            enabled_params.add(tex_uuid)
            print(f"  [This is a texture that is enabled: {param}, {groupname}]")
            cursor.execute("SELECT LocalPath, SRGB FROM Textures WHERE UUID = ?", (tex_uuid,))
            tex_result = cursor.fetchone()
            if not tex_result:
                debug_print("image_textures", f"  [MISS]  Texture UUID '{tex_uuid}' not found")
                continue

            debug_print("image_textures", f"Starting search for {param} in image texture nodegroups.")
            local_path, srgb_raw = tex_result
            srgb_flag = str(srgb_raw).strip().lower() == "true"
            color_space = "sRGB" if srgb_flag else "Non-Color"
            label = param if param else "<unnamed>"
            groupname = groupname
    #        print(f"Param: {param}, UUID: {tex_uuid}, GroupName: {groupname}")

            if param == "":
                base = os.path.basename(local_path).lower()
                param = base

            if param:

                debug_print("image_textures", f"{groupname} says it's param. Param is `{param}`. ")
                if ".dds" in param:
                    param, _ = param.split(".")
                    debug_print("image_textures", f"[DDS FILE].dds filename parameter - setting split param name: {param}.")
                param_to_uuid[tex_uuid] = param
                tex_nodegroup = next((n for n in nodes if n.type == 'GROUP' and n.node_tree and n.node_tree.name.split(" - ")[0].lower() == param.lower()), None)

                if tex_nodegroup:
                    param_to_uuid[tex_uuid] = tex_nodegroup.node_tree.name.lower()
                    debug_print("image_textures", f"   Nodegroup found: {(tex_nodegroup.node_tree.name.lower())}")
                    nodegroup_to_uuid[tex_nodegroup.node_tree.name.lower()] = tex_uuid
                    #used_tex_nodes.add(tex_nodegroup)
                else:
                    debug_print("image_textures", "Could not find tex nodegroup.")
                    if len(all_tex_results) - len(used_tex_nodes) < 2:
                        debug_print("image_textures", "Only one unused image texture remaining.")
                        tex_nodegroup = next((n for n in nodes if n.type == 'GROUP' and "Texture2DNode" in n.name and n.node_tree and n not in used_tex_nodes), None)
                        if tex_nodegroup:
                            debug_print("image_textures", "Tex nodegroup found by using the only one left.")

                if tex_nodegroup and tex_nodegroup.type == 'GROUP':
                    #for n intex_nodegroup.node_tree.nodes:
                    debug_print("image_textures", f"{param} found an image texture nodegroup; looking for the image texture node inside: {tex_nodegroup}")
                    node = next((n for n in tex_nodegroup.node_tree.nodes if n.type == "TEX_IMAGE"), None)
                    debug_print("image_textures", f"{(node)}")

## should this be one tab further to the left????
                    if not tex_nodegroup and (force_add_all or create_missing_nodes):
                        node = nodes.new(type='ShaderNodeTexImage')
                        node.label = node.name = label
                        node.location = (tex_x, tex_y)
                        tex_y -= 300
                        debug_print("image_textures", f"  [INFO]  Created missing TEX_IMAGE node for '{label}'")
##-----------

                    if node and node.type == 'TEX_IMAGE':
                        try:
                            old_tex_nodegroup = tex_nodegroup
                            new_tree = tex_nodegroup.node_tree.copy()   # duplicate datablock
                            tex_nodegroup.node_tree = new_tree          # reassign this node to point at the copy

                            #print(f"New nodegroup: {tex_nodegroup}")
                            node = next((n for n in tex_nodegroup.node_tree.nodes if n.type == "TEX_IMAGE"), None)
                            if node.image:
                                #if node.image.path == local_path, do not make new. ::todo
                                node.image = node.image.copy()
                            img = bpy.data.images.load(local_path, check_existing=True)
                            node.image = img
                            img = bpy.data.images.load(local_path, check_existing=True)
                            node.image = img
                            node.image.colorspace_settings.name = color_space
                            debug_print("image_textures", f"  [OK]  Set Image '{label}' = {os.path.basename(local_path)} ({color_space})")
                            used_tex_nodes.add(node)
                            used_tex_nodegroups.add(old_tex_nodegroup)
                            used_uuids.add(tex_uuid)

                            #print(f"Added image to nodegroup {old_tex_nodegroup}, param: {param}")
                        except Exception as e:
                            debug_print("image_textures", f"  [FAIL]  Failed to load image for '{label}': {e}")
                    elif node:
                        debug_print("image_textures", f"  [WARN]  Node '{label}' is type '{node.type}', not TEX_IMAGE")
                    else:
                        debug_print("image_textures", f"  [MISS]  Node '{label}' not found")
        else:
            disabled_uuids.add(tex_uuid)
            if not param:
                param = index
                index += 1
            #param_to_uuid[tex_uuid] = param
            #print(f"Texture `{param}` skipped, because it's marked Enabled: False in the database.")

    all_texture_nodes_set = set()
    all_texture_nodegroups_set = set()

    for nodegroup in nodes:
        if nodegroup.type == 'GROUP' and "Texture2DNode" in nodegroup.name and nodegroup.node_tree:
            node = next((n for n in nodegroup.node_tree.nodes if n.type == "TEX_IMAGE"), None)
            if node:
                all_texture_nodes_set.add(node) ## is objects, not instances (I think)
                all_texture_nodegroups_set.add(nodegroup)

    debug_print("image_textures", f"Are there are more texture nodes present than are used? : {len(all_texture_nodegroups_set)} > {len(used_tex_nodes)}")


    #used_tex_nodegroups
    #all_tex_results = set()
    #unnamed_tex_results = set()
    #used_tex_nodes = set()
    #used_tex_nodegroups = set()
    #disabled_uuids = set()
    #all_tex_uuids = set()
    #enabled_params = set()
    #print(f" length of all_texture_nodegroups_set: {len(all_texture_nodegroups_set)}")
    #print(f"length of all tex uuids: {len(all_tex_uuids)}")
    #print(f"length of all enabled_params: {len(enabled_params)}")
    #print(f" length of unnamed tex results: {len(unnamed_tex_results)}")
    #print(f" length of disabled_uuids: {len(disabled_uuids)}")

    enabled_uuids = all_tex_uuids - disabled_uuids
    #print(f"enabled uuids:: {enabled_uuids}")
    unused_uuids = enabled_uuids - used_uuids
    #print(f"Unused uuids: {unused_uuids}")

    unused_texture_nodegroups = set()

    unused_texture_nodegroups = all_texture_nodes_set - used_tex_nodes ## is actually nodes, but called 'nodegroups' to save me having to change variable names in testing.
    unused_texture_nodegroups2 = all_texture_nodegroups_set - used_tex_nodegroups # -- actually nodegroups
    debug_print("image_textures", "Used tex nodes:")

    debug_print("image_textures", used_tex_nodes)
    debug_print("image_textures", "")
    unused_texnodes_names = set()

    debug_print("image_textures", "unused tex nodes:")
    debug_print("image_textures", unused_texture_nodegroups)
    debug_print("image_textures", "")
    #print(nodegroup_to_uuid)
    if unused_uuids:
        #print("Not adding any materials in matgen temporarily. Remove this later.")
        #continue
        for nodegroup in unused_texture_nodegroups2:
            node = nodegroup.node_tree
            label = node.name
            label_parts = label.split(" - ")

            if label_parts[0] == "Texture2D":
                label = label_parts[1]
            else:
                label = label_parts[0]

            print(f"node name as label: {label}")

            if node in used_tex_nodes:
                print(f"Node {node} in used_tex_nodes")
                continue


            else:

                cursor.execute("SELECT UUID, LocalPath, SRGB FROM Textures WHERE Template = ?", (label,))
                debug_print(f"image_textures", f"Node label searched for by label: {label}")
                found_texture = cursor.fetchone()
                if found_texture:
                    print(f"found texture by label: {label}")
                    #continue
                    uuid, local_path, srgb_raw = found_texture

                elif unused_uuids:
                    print("Nothing found by the label.")
                    print(label)
    #    param_to_uuid[tex_uuid] = tex_nodegroup.node_tree.name.lower()
    #    debug_print("image_textures", f"   Nodegroup found: {(tex_nodegroup.node_tree.name.lower())}")
    #    nodegroup_to_uuid[tex_nodegroup.node_tree.name.lower()] = tex_uuid
                    for uuid in unused_uuids:
                        uuid_test = uuid
                    #nodegroup_to_uuid[tex_nodegroup.node_tree.name.lower()] = tex_uuid
                    #param_to_uuid[uuid] = param
                    #for uuid in
                    cursor.execute("SELECT LocalPath, SRGB, Template FROM Textures WHERE UUID = ?", (uuid_test,))
                    debug_print(f"image_textures", f"Node label searched for by UUID: {uuid_test}")
                    found_texture = cursor.fetchone()
                    if found_texture:
                        print(f"found texture by uuid: {uuid_test}")
                        #continue
                        local_path, srgb_raw, label = found_texture
                        uuid = uuid_test

            if uuid:
                if uuid in disabled_uuids:
                    print(f"UUID {uuid}/ is disabled. Not continuing.")
                    continue
                srgb_flag = str(srgb_raw).strip().lower() == "true"
                color_space = "sRGB" if srgb_flag else "Non-Color"

                debug_print("image_textures", f"Found texture == `{found_texture}`")
                try:
                    print(f"Found a texture, apparently. Node: {node}. Label: {label} ")

                    img = bpy.data.images.load(local_path, check_existing=True)
                    node.image = img
                    node.image.colorspace_settings.name = color_space
                    debug_print("image_textures", f"  [OK]  Set Image '{label}' = {os.path.basename(local_path)} ({color_space})")
                    used_tex_nodes.add(node)
                except Exception as e:
                    debug_print("image_textures", f"  [FAIL]  Failed to load image for '{label}': {e}")

            else:
                debug_print("image_textures", f"  [MISS]  Texture label '{label}' not found in database.")
                unused_texnodes_names.add(node.name)
                continue

    # === UPDATE UV MAP SELECTION === #
    print("\n[INFO] === Updating UV Map Selection. ===")
    uvmap_nodes = set()
    uvmap_frames = {}
    uv_index_pairs = {}
    delete_uv_frames = True
    #nodes = new_mat.node_tree.nodes
    for node in nodes:
        if node.type == "UVMAP":
            uvmap_nodes.add(node)
        if node.type == "FRAME" and "Index" in node.label:
            frame_loc_full = node.location
            uvmap_frames[node] = node.location

    from mathutils import Vector
    for uvmap in uvmap_nodes:
        location = uvmap.location
        offset = Vector((25.0, +40.0))
        likely_frame_location = location + offset
        for entry in uvmap_frames:
            frame_location = uvmap_frames[entry]
            if frame_location == likely_frame_location:
                uv_index_pairs[uvmap] = entry
                index_label = entry.label.split("_")[1]
                idx = int(index_label)
                uv_map_names = [uv.name for uv in obj.data.uv_layers]
                if uv_map_names:
                    uvmap.uv_map = uv_map_names[idx] ## set it to the UV index given in the file
                    #print(f"Set UV map to {uv_map_names[idx]}")
    if delete_uv_frames:
        for node in uvmap_frames:
            nodes.remove(node)

    # === VIRTUAL TEXTURE PARAMS  ===
    print("\n[INFO] === Applying Virtual Texture Parameters ===")
    cursor.execute("""
        SELECT VirtualTexture_UUID
        FROM Material_VirtualTextureParameters
        WHERE Material_UUID = ?
    """, (material_uuid,))
    vt_results = cursor.fetchall()


    if not vt_results:
        debug_print("VTs", "  [INFO]  No virtual textures found.")
    else:
        for (vt_uuid,) in vt_results:
            debug_print("VTs", f"  [INFO]  VT UUID: {vt_uuid}")

            # Step 1: Find GTexFileName
            cursor.execute("""
                SELECT GTexFileName
                FROM VirtualTextureBanks
                WHERE VirtualTexture_ID = ?
            """, (vt_uuid,))
            bank_result = cursor.fetchone()
            if not bank_result:
                debug_print("VTs", f"  [MISS]  No VirtualTextureBank entry for UUID {vt_uuid}")
                continue

            gtex_filename = bank_result[0]

            # Step 2: Fetch all matching VT_Files
            cursor.execute("""
                SELECT TypeName, LocalPath
                FROM VirtualTexture_Files
                WHERE GTexFileName = ?
            """, (gtex_filename,))
            vt_files = cursor.fetchall()

            if not vt_files:
                debug_print("VTs", f"  [MISS]  No VT_Files found for GTexFileName {gtex_filename}")
                continue

            nodegroup = next((n for n in nodes if "VirtualTextureNode" in n.name), None)
            debug_print("VTs", f"Found VirtualTextureNode nodegroup for {vt_uuid}")
            if nodegroup:
                nodegroups = list((n for n in nodes if "VirtualTextureNode" in n.name))
                if len(nodegroups) > 1:
                    debug_print("VTs", "More than one VT nodegroup found in this material. Not implemented yet...") #, will assign randomly...??")

                else:
                    debug_print("VTs", "Only one nodegroup - continuing.")

            if nodegroup and nodegroup.type == 'GROUP':
                vt_data = {}
                vt_nodes = set()

                for typename, local_path in vt_files:
                    if "F:" in local_path:
                        print("F in local_path; changing.")
                        local_path = local_path.replace("F:", "D:")

                    label = typename
                    color_space = "sRGB" if typename.lower() == "albedo" else "Non-Color"
                    if not label:
                        debug_print("VTs", f"  [MISS]  Node '{label}' not found")

                    node = next((n for n in nodegroup.node_tree.nodes if n.label == label), None)
                    vt_nodes.add(node)
                    vt_data[node] = label, local_path, color_space

                    if not node and (force_add_all or create_missing_nodes):
                        node = nodes.new(type='ShaderNodeTexImage')
                        node.label = node.name = label
                        node.location = (tex_x, tex_y)
                        tex_y -= 300
                        debug_print("VTs", f"  [INFO]  Created missing TEX_IMAGE node for '{label}'")

                    elif node:
                        debug_print("VTs", f"  [WARN]  Node '{label}' is type '{node.type}', not TEX_IMAGE")


                    if len(vt_nodes) == 3:
                        new_tree = nodegroup.node_tree.copy()   # duplicate datablock
                        nodegroup.node_tree = new_tree          # reassign this node to point at the copy

                        for imagenode in vt_nodes:
                            try:
                                #print("cancelling VTs temporarily.")
                                #continue
                                label, local_path, color_space = vt_data[imagenode]

                                
                                temp_path = local_path.split("_VTs")[1]
                                print(f"  VT found: {label} - {temp_path}")
                                
                                node = next((n for n in nodegroup.node_tree.nodes if n.label == label), None)
                                if node.image:
                                    node.image = node.image.copy()
                                img = bpy.data.images.load(local_path, check_existing=True)
                                node.image = img

                                img = bpy.data.images.load(local_path, check_existing=True)
                                node.image = img
                                node.image.colorspace_settings.name = color_space
                                debug_print("VTs", f"  [OK]  Set VT Image '{label}' = {os.path.basename(local_path)} ({color_space})")

                            except Exception as e:
                                debug_print("VTs", f"  [FAIL]  Failed to load VT image for '{label}': {e}")
        print()

    print("[INFO]  Finished all VTs.")
    
    #print(f"# ------------- MATERIAL APPLICATION FOR {object_id} COMPLETE --------------------#")

show_advanced_options = False


# === PANELS ===
def draw_bg3_panel(self, context):
    
    layout = self.layout
    props = context.scene.bg3_matbuilder_props
    
    
    lookup_box = layout.box()
    lookup_box.label(text="Search the Database:")
    lookup_box.prop(props, "lookup_string")
    filter_dropdown = lookup_box.row()

    filter_dropdown.prop(props, "filter_lookup", icon="TRIA_DOWN" if props.filter_lookup else "TRIA_RIGHT", icon_only=False, emboss=True)

    if props.filter_lookup:
        
        filter_options = lookup_box.column(align=True)
#        filter_options.prop(props, "find_mesh")
        filter_options.prop(props, "accept_partial_words")
        filter_options.separator()
        filter_options.prop(props, "find_animation") # defaults to no
        filter_options.prop(props, "exclude_mesh") # to only import animation + armature [later, lead this into auto-constraining exisiting armature to animation arma. #TODO
        filter_options.prop(props, "include_creatures") # y
        filter_options.prop(props, "include_characters") #y
        filter_options.prop(props, "include_decorations") #y
        filter_options.prop(props, "include_furniture") #y
        filter_options.prop(props, "include_buildings") #y
        filter_options.prop(props, "include_loot") #y
        filter_options.prop(props, "include_tools") #y
        filter_options.prop(props, "include_weapons") #y
        filter_options.prop(props, "include_nature") #y
        filter_options.prop(props, "include_clothing") #y # also includes accessories etc, anything tied to race/gender 
        filter_options.prop(props, "include_generic") #y
        filter_options.prop(props, "include_HLOD") #n

    lookup_box.operator("bg3.run_lookup", text="Run Lookup")
    layout.separator()

    # === Import UI ===
    layout.label(text="Import GR2:")
    layout.prop(props, "visualbank_name")
    layout.operator("bg3.import_visualbank", text="Import VisualBank GR2")
    layout.separator()

    # === Existing: Material Builder UI ===
    layout.label(text="Apply BG3 Material:")
    box2 = layout.box()
    row2 = box2.row()
    row2.prop(props, "show_overrides", icon="TRIA_DOWN" if props.show_overrides else "TRIA_RIGHT", icon_only=False, emboss=True)
    if props.show_overrides:
        col2 = box2.column(align=True)
        col2.prop(props, "object_id_override")
        col2.prop(props, "material_name_override")
    box = layout.box()
    row = box.row()
    row.prop(props, "show_advanced_options", icon="TRIA_DOWN" if props.show_advanced_options else "TRIA_RIGHT", icon_only=False, emboss=True)
    #row.label(text="Advanced Options")
    if props.show_advanced_options:
        col = box.column(align=True)
        col.prop(props, "force_new_template_file")
        col.prop(props, "start_at_val")
        col.prop(props, "force_new_template")
        col.prop(props, "disable_patterns")
        col.prop(props, "suppress_dead_nodes")
        col.prop(props, "new_nodegroups")
        col.prop(props, "reuse_existing")
        col.prop(props, "force_add_all")
        col.prop(props, "create_missing_nodes")
        col.prop(props, "dry_run")
    layout.operator("bg3.run_material_logic", text="Create Material")

class BG3_PT_MaterialBuilderShaderPanel(Panel):
    bl_label = "BG3 Material Builder"
    bl_idname = "BG3_PT_material_builder_shader"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'Mat_Builder'

    def draw(self, context):
        draw_bg3_panel(self, context)

class BG3_PT_MaterialBuilder3DViewPanel(Panel):
    bl_label = "BG3 Material Builder"
    bl_idname = "BG3_PT_material_builder_3dview"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Mat_Builder'

    def draw(self, context):
        draw_bg3_panel(self, context)

# === BUTTON HANDLERS ===

class BG3_OT_ImportVisualBank(bpy.types.Operator):
    bl_idname = "bg3.import_visualbank"
    bl_label = "Import VisualBank GR2"

    def execute(self, context):
        props = context.scene.bg3_matbuilder_props
        vb_name = props.visualbank_name.strip()
        if not vb_name:
            self.report({'ERROR'}, "VisualBank name is empty")
            return {'CANCELLED'}

        vb_data = get_visualbank_data(vb_name)
        if not vb_data:
            self.report({'ERROR'}, f"VisualBank '{vb_name}' not found in DB")
            return {'CANCELLED'}
    ####### :: add a thing here to give a list of potential matches to pick from to try again. ##############

        existing_objects = set(bpy.context.scene.objects)
        import_gr2(vb_data['LocalPath'].replace("F:", "D:")) # TEMP FIX #FIXME 
        new_objects = [obj for obj in bpy.context.scene.objects if obj not in existing_objects and obj.type == 'MESH']

        # Delete LOD objects ending with _LOD\d+
        lod_pattern = re.compile(r'.*_LOD\d+$')
        lod_objects = [obj for obj in new_objects if lod_pattern.match(obj.name)]

        for obj in lod_objects:
            bpy.data.objects.remove(obj, do_unlink=True)

        self.report({'INFO'}, f"Deleted {len(lod_objects)} LOD mesh{'es' if len(lod_objects) != 1 else ''}")

        if not new_objects or all(obj in lod_objects for obj in new_objects):
            self.report({'WARNING'}, "No non-LOD mesh objects remain after deletion")

        return {'FINISHED'}


class BG3_OT_RunMaterialLogic(bpy.types.Operator):
    bl_idname = "bg3.run_material_logic"
    bl_label = "Run Material Logic"


    def execute(self, context):
        
        MatGen_start = datetime.now()

        debug_print("general_setup", f"\n" * 12)
        debug_print("general_setup", f" " * 13 + "=" * 40)
        print("  === MatGen started at", MatGen_start, "===")
        debug_print("general_setup", f" " * 17 + "=" *32 + "\n")

        index = 0
        objects_queue, obj_count = create_objects_queue(context)

        objects_materialed = []
        error_compilation = []

        while index < obj_count:
            obj_name, errors = run_material_application(context, objects_queue, index)
            objects_materialed.append(obj_name)
            index += 1
            print("")
            print(f"Material application complete for {obj_name}.")
            for err in errors:
                err = obj_name + ": " + err
                error_compilation.append(err)

        if len(objects_materialed) > 1:
            print(f"These objects were processed: {objects_materialed}.")
        if len(objects_queue) == 0:
            err = "No objects selected to apply materials to."
            error_compilation.append(err)
        if len(objects_queue) > 0 and len(objects_materialed) < len(objects_queue):
            err = f"Not all selected objects had materials applied. ({len(objects_queue)} selected, {len(objects_materialed)} materials applied.)"
            error_compilation.append(err)
        
        print()
        if error_compilation:
            print("The following errors occurred:")
            print(error_compilation)
        else:
            print("There were no major errors.")
        print()

        MatGen_end = datetime.now()
        debug_print("general_setup", f" " * 12 + "=" * 41)
        print(f"       * === FINISHED  at {MatGen_end}  === *")
        debug_print("general_setup", f" " * 16 + "="*33 + "\n")

        MatGen_duration = MatGen_start - MatGen_end
        print(f"lookup Duration: {MatGen_duration}")

        return {'FINISHED'}



class BG3_OT_RunLookup(bpy.types.Operator):
    bl_idname = "bg3.run_lookup"
    bl_label = "Run Lookup"


## LATER add the 'match to selected', not yet tho.

    def execute(self, context):
        
        lookup_start = datetime.now()

        debug_print("general_setup", f"\n" * 12)
        debug_print("general_setup", f" " * 13 + "=" * 40)
        print("  === Lookup started at", lookup_start, "===")
        debug_print("general_setup", f" " * 17 + "=" *32 + "\n")

        
        error_compilation = []



        
        start_lookup(context) # verifies selection, runs initial lookup, returns list of options if any.

        #error_compilation.append(err)
        
        
        print()
        if error_compilation:
            print("The following errors occurred:")
            print(error_compilation)
        else:
            print("There were no major errors.")
        print()

        lookup_end = datetime.now()
        debug_print("general_setup", f" " * 12 + "=" * 41)
        print(f"       * === FINISHED  at {lookup_end}  === *")
        debug_print("general_setup", f" " * 16 + "="*33 + "\n")

        lookup_duration = lookup_start - lookup_end
        print(f"lookup Duration: {lookup_duration}")

        return {'FINISHED'}




# === REGISTRATION ===
classes = (
    BG3_MaterialBuilderProps,
    BG3_OT_RunLookup,
    BG3_OT_ImportVisualBank,
    BG3_OT_RunMaterialLogic,
    BG3_PT_MaterialBuilderShaderPanel,
    BG3_PT_MaterialBuilder3DViewPanel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.bg3_matbuilder_props = bpy.props.PointerProperty(type=BG3_MaterialBuilderProps)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.bg3_matbuilder_props

if __name__ == "__main__":
    register()
