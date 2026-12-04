
import c4d

from jiko_bridge_c4d.jb_types import JbObject
from jiko_bridge_c4d.scene.jb_scene_container import JbSceneContainer


class JbSceneInstance(JbSceneContainer):
    """Instance and placeholder management for Cinema 4D."""

    def create_instance(self, container, asset, parent=None, source=None):
        instance = c4d.BaseObject(c4d.Oinstance)
        instance.SetName(self.instance_name(asset))
        instance[c4d.INSTANCEOBJECT_LINK] = container
        instance[c4d.INSTANCEOBJECT_RENDERINSTANCE_MODE] = 1
        for key, bc in container.GetUserDataContainer():
            self._set_user_data(instance, bc[c4d.DESC_NAME], container[key])

        if parent is not None:
            instance.InsertUnder(parent)
        else:
            self.source.InsertObject(instance)

        if source is not None:
            instance.SetMg(source.GetMg())
        instance.SetBit(c4d.BIT_ACTIVE)
        return instance

    def replace_instance(self, instance, container, asset) -> JbObject:
        """Point an existing instance at another container, keeping its transform."""
        instance[c4d.INSTANCEOBJECT_LINK] = container
        instance.SetName(self.instance_name(asset))
        self.copy_asset(container, instance)
        return instance

    def get_names_from_placeholder(self, obj) -> list[str]:
        names = set()

        if (
            not obj.IsInstanceOf(c4d.Opolygon)
            and obj.GetType() != c4d.Oalembicgenerator
        ):
            return []

        if obj.IsInstanceOf(c4d.Opolygon) and obj.GetPointCount() != 4:
            return []

        alembic = obj.GetType() == c4d.Oalembicgenerator

        for tag in obj.GetTags():
            tag_type = (
                tag.GetDataInstance()[c4d.ALEMBIC_REALTAG_TYPE]
                if alembic
                else tag.GetType()
            )

            if tag_type == c4d.Ttexture:
                material = (
                    tag[c4d.TEXTURETAG_MATERIAL]
                    if tag.GetType() == c4d.Ttexture
                    else None
                )
                if material:
                    names.add(material.GetName())

            elif tag_type == c4d.Tpolygonselection:
                selection_name = tag.GetName()
                if selection_name:
                    names.add(selection_name)

        return list(names)

    def replace_instances_with_placeholders(self, objects, source) -> list[JbObject]:
        if not objects:
            return []

        new_objects = []

        for obj in objects:
            if not obj.CheckType(c4d.Oinstance):
                continue
            info = self.asset_of(obj)
            if not info:
                continue
            placeholder = self.create_placeholder(
                info,
                obj.GetMg(),
                source,
            )
            source.InsertObject(placeholder)
            new_objects.append(placeholder)

            obj.Remove()

        return new_objects

    def create_placeholder(self, asset_model, transform, source) -> JbObject:
        name = asset_model.scene_key

        material = c4d.BaseMaterial(c4d.Mmaterial)
        material.SetName(name)

        source.InsertMaterial(material)

        prim = c4d.BaseObject(c4d.Oplane)
        prim[c4d.PRIM_PLANE_WIDTH] = 100
        prim[c4d.PRIM_PLANE_HEIGHT] = 100
        prim[c4d.PRIM_PLANE_SUBW] = 1
        prim[c4d.PRIM_PLANE_SUBH] = 1

        obj = c4d.utils.SendModelingCommand(
            command=c4d.MCOMMAND_CURRENTSTATETOOBJECT,
            list=[prim],
            mode=c4d.MODELINGCOMMANDMODE_ALL,
            doc=self.source,
        )

        if obj and len(obj) > 0:
            obj = obj[0]
        else:
            obj = prim

        obj.SetMg(transform)
        obj.SetName(name)

        stag = obj.MakeTag(c4d.Tpolygonselection)
        stag.SetName(name)

        bs = stag.GetBaseSelect()
        bs.Select(0)

        mtag = obj.MakeTag(c4d.Ttexture)
        mtag[c4d.TEXTURETAG_MATERIAL] = material

        return obj
