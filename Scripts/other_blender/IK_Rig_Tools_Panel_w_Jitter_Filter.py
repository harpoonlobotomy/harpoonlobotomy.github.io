bl_info = {
    "name": "IK Toolkit",
    "blender": (3, 0, 0),
    "category": "Rigging",
    "version": (1, 0, 0),
    "author": "OpenAI + User"
}

import bpy
from bpy.props import (
    FloatProperty, IntProperty, BoolProperty, EnumProperty, PointerProperty
)

# Session-wide property
session_props = {
    "chain_length": 1,
    "saved_bones": []
}

class IKToolkitProperties(bpy.types.PropertyGroup):
    chain_length: bpy.props.IntProperty(
        name="Chain Length",
        default=1,
        min=1,
        update=lambda self, context: session_props.update({"chain_length": self.chain_length})
    )

class IKTOOLS_OT_clear_constraints(bpy.types.Operator):
    bl_idname = "iktools.clear_constraints"
    bl_idname = "iktools.clear_constraints"
    bl_label = "Clear All Constraints"

    def execute(self, context):
        armature = context.object
        if not armature or armature.type != 'ARMATURE':
            self.report({'WARNING'}, "Select an armature")
            return {'CANCELLED'}

        bpy.ops.object.mode_set(mode='POSE')
        count = 0
        for pbone in armature.pose.bones:
            constraints = pbone.constraints
            for con in list(constraints):
                constraints.remove(con)
                count += 1

        self.report({'INFO'}, f"Removed {count} constraints from all bones.")
        print(f"Removed {count} constraints from all bones.")
        return {'FINISHED'}

class IKTOOLS_OT_select_ik_bones(bpy.types.Operator):
    bl_idname = "iktools.select_ik_bones"
    bl_label = "Select IK Bones"

    def execute(self, context):
        armature = context.object
        if not armature or armature.type != 'ARMATURE':
            self.report({'WARNING'}, "Select an armature")
            return {'CANCELLED'}

        bpy.ops.pose.select_all(action='DESELECT')

        for pbone in armature.pose.bones:
            if any(con.type == 'IK' for con in pbone.constraints):
                pbone.bone.select = True

        self.report({'INFO'}, "Selected bones with IK constraints")
        return {'FINISHED'}

class IKTOOLS_OT_add_ik(bpy.types.Operator):
    bl_idname = "iktools.add_ik"
    bl_label = "Add IK Constraints"

    def execute(self, context):
        armature = context.object
        chain_length = context.scene.ik_toolkit.chain_length
        bpy.ops.object.mode_set(mode='POSE')
        for bone in context.selected_pose_bones:
            empty_name = f"Empty_{bone.name}"
            if empty_name not in bpy.data.objects:
                self.report({'WARNING'}, f"Missing empty for {bone.name}")
                continue

            constraint = bone.constraints.get("IK") or bone.constraints.new('IK')
            constraint.name = "IK"
            constraint.target = bpy.data.objects[empty_name]
            constraint.chain_count = chain_length
            constraint.use_rotation = True
        return {'FINISHED'}

class IKTOOLS_OT_create_empties(bpy.types.Operator):
    bl_idname = "iktools.create_empties"
    bl_label = "Create Empties + Constrain"

    def execute(self, context):
        armature = context.object
        bpy.ops.object.mode_set(mode='POSE')
        bpy.ops.object.mode_set(mode='OBJECT')

        created_empties = []

        # Get all objects in the same collection as the armature
        armature_collections = [col for col in bpy.data.collections if armature.name in [obj.name for obj in col.objects]]

        if not armature_collections:
            self.report({'WARNING'}, "Armature is not in any collection.")
            return {'CANCELLED'}

        target_collection = armature_collections[0]  # Use the first collection found containing the armature


        

        for bone in armature.data.bones:
            if "IK" in bone.name: # is very hacky but bone.select isn't valid api (anymore?) # change
            #if bone.select: # bone.select does not exist
                empty_name = f"Empty_{bone.name}"

                # Search for existing empty in the same collection
                existing_empty = None
                for obj in target_collection.objects:
                    if obj.name == empty_name and obj.type == 'EMPTY':
                        existing_empty = obj
                        break

                if existing_empty:
                    empty = existing_empty
                else:
                    empty = bpy.data.objects.new(empty_name, None)
                    target_collection.objects.link(empty)
                    empty.empty_display_type = 'ARROWS'
                    empty.empty_display_size = 0.1

                    # Place the empty at the tail of the bone in world space
                    bone_tail_world = armature.matrix_world @ bone.tail_local
                    empty.matrix_world.translation = bone_tail_world

                # Remove existing constraints to avoid duplicates
                for c in empty.constraints:
                    if c.type in {'COPY_LOCATION', 'COPY_ROTATION'}:
                        empty.constraints.remove(c)

                # Add location constraint to bone tail
                loc_constraint = empty.constraints.new('COPY_LOCATION')
                loc_constraint.target = armature
                loc_constraint.subtarget = bone.name
                loc_constraint.target_space = 'WORLD'
                loc_constraint.owner_space = 'WORLD'
                loc_constraint.head_tail = 1.0  # tail

                # Add rotation constraint (whole bone)
                rot_constraint = empty.constraints.new('COPY_ROTATION')
                rot_constraint.target = armature
                rot_constraint.subtarget = bone.name
                rot_constraint.target_space = 'WORLD'
                rot_constraint.owner_space = 'WORLD'

                created_empties.append(empty)

        # Now select all the reused + newly created empties:
        bpy.ops.object.select_all(action='DESELECT')
        for empty in created_empties:
            empty.select_set(True)

        if created_empties:
            context.view_layer.objects.active = created_empties[0]

        return {'FINISHED'}


class IKTOOLS_OT_bake_empties(bpy.types.Operator):
    bl_idname = "iktools.bake_empties"
    bl_label = "Bake Empties"

    def execute(self, context):
        selected = [obj for obj in context.selected_objects if obj.type == 'EMPTY']
        bpy.ops.nla.bake(frame_start=context.scene.frame_start,
                         frame_end=context.scene.frame_end,
                         only_selected=True,
                         visual_keying=True,
                         clear_constraints=True,
                         bake_types={'OBJECT'})
        for obj in selected:
            for fcurve in obj.animation_data.action.fcurves:
                fcurve.extrapolation = 'CONSTANT'
        return {'FINISHED'}

class IKTOOLS_OT_update_chain(bpy.types.Operator):
    bl_idname = "iktools.update_chain"
    bl_label = "Update Chain Length"

    def execute(self, context):
        # Remember current mode
        original_mode = context.mode

        # Switch to Pose mode if not already
        if original_mode != 'POSE':
            bpy.ops.object.mode_set(mode='POSE')

        chain_length = context.scene.ik_toolkit.chain_length
        for bone in context.selected_pose_bones:
            for con in bone.constraints:
                if con.type == 'IK':
                    con.chain_count = chain_length

        # Restore original mode if changed
        if original_mode != 'POSE':
            bpy.ops.object.mode_set(mode=original_mode)

        return {'FINISHED'}


class IKTOOLS_OT_toggle_ik_enabled(bpy.types.Operator):
    bl_idname = "iktools.toggle_ik"
    bl_label = "Toggle IK"

    def execute(self, context):
        obj = context.object
        original_mode = obj.mode

        if original_mode != 'POSE':
            bpy.ops.object.mode_set(mode='POSE')

        toggle_to = None
        for bone in obj.pose.bones:
            ik = bone.constraints.get("IK")
            if ik and ik.type == 'IK':
                if toggle_to is None:
                    toggle_to = not ik.enabled
                ik.enabled = toggle_to

        if original_mode != 'POSE':
            bpy.ops.object.mode_set(mode=original_mode)

        return {'FINISHED'}


class IKTOOLS_OT_toggle_rotation(bpy.types.Operator):
    bl_idname = "iktools.toggle_rotation"
    bl_label = "Toggle IK Rotation"

    def execute(self, context):
        obj = context.object

        toggle_to = None
        for bone in obj.pose.bones:
            ik = bone.constraints.get("IK")
            if ik and ik.type == 'IK':
                if toggle_to is None:
                    toggle_to = not ik.use_rotation
                ik.use_rotation = toggle_to

        return {'FINISHED'}

class JitterFilterProperties(bpy.types.PropertyGroup):
    jitter_threshold: FloatProperty(name="Threshold", default=0.01, min=0.0)
    transition_smoothing: IntProperty(name="Smoothing Frames", default=2, min=0)
    frame_start: IntProperty(name="Start Frame", default=1)
    frame_end: IntProperty(name="End Frame", default=250)
    remove_one_frame: BoolProperty(name="Remove 1-Frame Flickers", default=True)
    axes_to_filter: EnumProperty(
        name="Channels",
        items=[
            ('location', "Location", "Filter Location Curves"),
            ('rotation', "Rotation", "Filter Rotation Curves"),
            ('both', "Both", "Filter Location and Rotation")
        ],
        default='both'
    )
    filter_x: BoolProperty(name="X", default=True)
    filter_y: BoolProperty(name="Y", default=True)
    filter_z: BoolProperty(name="Z", default=True)
    filter_w: BoolProperty(name="W", default=True)

class JITTERFILTER_OT_apply_filter(bpy.types.Operator):
    bl_idname = "object.jitter_filter_apply"
    bl_label = "Apply Jitter Filter"

    def execute(self, context):
        props = context.scene.jitter_filter_props

        AXES_TO_FILTER = []
        if props.axes_to_filter in ('location', 'both'):
            AXES_TO_FILTER.append('location')
        if props.axes_to_filter in ('rotation', 'both'):
            AXES_TO_FILTER.append('rotation')

        CHANNEL_MASK = []
        if props.filter_x: CHANNEL_MASK.append('x')
        if props.filter_y: CHANNEL_MASK.append('y')
        if props.filter_z: CHANNEL_MASK.append('z')
        if props.filter_w: CHANNEL_MASK.append('w')

        def get_axis_index(axis):
            return {'w': 0, 'x': 1, 'y': 2, 'z': 3}[axis]

        def ensure_keyframe(fcurve, frame):
            if frame not in [kp.co[0] for kp in fcurve.keyframe_points]:
                fcurve.keyframe_points.insert(frame, fcurve.evaluate(frame), options={'FAST'})

        def flatten(fcurve):
            keyframes = [kp for kp in fcurve.keyframe_points if props.frame_start <= kp.co[0] <= props.frame_end]
            if len(keyframes) < 3:
                return

            values = [pt.co[1] for pt in keyframes]
            new_values = values[:]

            if props.remove_one_frame:
                for i in range(1, len(values) - 1):
                    if abs(values[i] - values[i - 1]) > props.jitter_threshold and abs(values[i] - values[i + 1]) > props.jitter_threshold:
                        if abs(values[i - 1] - values[i + 1]) < props.jitter_threshold:
                            new_values[i] = values[i - 1]

            last_held_value = new_values[0]
            for i in range(1, len(new_values)):
                if abs(new_values[i] - last_held_value) < props.jitter_threshold:
                    new_values[i] = last_held_value
                else:
                    last_held_value = new_values[i]

            if props.transition_smoothing > 0:
                for i in range(len(new_values)):
                    start = max(0, i - props.transition_smoothing)
                    end = min(len(new_values), i + props.transition_smoothing + 1)
                    window = new_values[start:end]
                    new_values[i] = sum(window) / len(window)

            for i, val in enumerate(new_values):
                keyframes[i].co[1] = val
                keyframes[i].handle_left_type = 'AUTO_CLAMPED'
                keyframes[i].handle_right_type = 'AUTO_CLAMPED'
            fcurve.update()

        total = 0
        selected_objects = [obj for obj in context.selected_objects if obj.animation_data and obj.animation_data.action]

        if not selected_objects:
            self.report({'ERROR'}, "No selected object with animation data found.")
            return {'CANCELLED'}

        for obj in context.selected_objects:
            if not obj.animation_data or not obj.animation_data.action:
                continue
            for fcurve in obj.animation_data.action.fcurves:
                if any(prop in fcurve.data_path for prop in AXES_TO_FILTER):
                    for axis in CHANNEL_MASK:
                        if fcurve.array_index == get_axis_index(axis):
                            ensure_keyframe(fcurve, props.frame_start)
                            ensure_keyframe(fcurve, props.frame_end)
                            flatten(fcurve)
                            total += 1

        self.report({'INFO'}, f"Filtered {total} F-Curves")
        return {'FINISHED'}

class IKTOOLS_OT_save_selected(bpy.types.Operator):
    bl_idname = "iktools.save_selected_bones"
    bl_label = "Save Selected Bones"

    def execute(self, context):
        session_props["saved_bones"] = [b.name for b in context.selected_pose_bones]
        self.report({'INFO'}, f"Saved {len(session_props['saved_bones'])} bones")
        return {'FINISHED'}

class IKTOOLS_OT_select_saved(bpy.types.Operator):
    bl_idname = "iktools.select_saved_bones"
    bl_label = "Select Saved Bones"

    def execute(self, context):
        armature = context.object
        bpy.ops.pose.select_all(action='DESELECT')
        for name in session_props["saved_bones"]:
            if name in armature.pose.bones:
                armature.pose.bones[name].bone.select = True
        return {'FINISHED'}

class IKTOOLS_PT_panel(bpy.types.Panel):
    bl_label = "IK Toolkit"
    bl_idname = "IKTOOLS_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Rig Tools'

    def draw(self, context):
        layout = self.layout
        props = context.scene.ik_toolkit
        jit = context.scene.jitter_filter_props
        layout.operator("iktools.clear_constraints")
        layout.operator("iktools.select_ik_bones")
        layout.separator()
        layout.operator("iktools.create_empties")
        layout.operator("iktools.bake_empties")
        layout.separator()
        layout.operator("iktools.add_ik")
        layout.prop(props, "chain_length")
        layout.operator("iktools.update_chain")
        layout.separator()
        layout.operator("iktools.toggle_ik")
        layout.operator("iktools.toggle_rotation")
        layout.separator()
        # Jitter Filter UI block (above saved bones)
        layout.label(text="Jitter Filter")
        layout.prop(jit, "jitter_threshold")
        layout.prop(jit, "transition_smoothing")
        layout.prop(jit, "frame_start")
        layout.prop(jit, "frame_end")
        layout.prop(jit, "remove_one_frame")
        layout.prop(jit, "axes_to_filter")

        row = layout.row(align=True)
        row.prop(jit, "filter_w", toggle=True)
        row.prop(jit, "filter_x", toggle=True)
        row.prop(jit, "filter_y", toggle=True)
        row.prop(jit, "filter_z", toggle=True)

        layout.operator("object.jitter_filter_apply")
        layout.separator()

        layout.operator("iktools.save_selected_bones")
        layout.operator("iktools.select_saved_bones")
        #layout.label(text="TODO: Jitter Fix")

classes = [
    IKToolkitProperties,
    IKTOOLS_OT_clear_constraints,
    IKTOOLS_OT_select_ik_bones,
    IKTOOLS_OT_create_empties,
    IKTOOLS_OT_bake_empties,
    IKTOOLS_OT_add_ik,
    IKTOOLS_OT_update_chain,
    IKTOOLS_OT_toggle_ik_enabled,
    IKTOOLS_OT_toggle_rotation,
    JitterFilterProperties,
    JITTERFILTER_OT_apply_filter,
    IKTOOLS_OT_save_selected,
    IKTOOLS_OT_select_saved,
    IKTOOLS_PT_panel
]

register_ops = []  # your existing operator classes

for cls in register_ops:
    classes.append(cls)
    
def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ik_toolkit = PointerProperty(type=IKToolkitProperties)
    bpy.types.Scene.jitter_filter_props = PointerProperty(type=JitterFilterProperties)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.ik_toolkit
    del bpy.types.Scene.jitter_filter_props



if __name__ == "__main__":
    register()