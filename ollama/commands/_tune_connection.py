import billmgr.session as session
import xml.etree.ElementTree as ET

def tune_connection():
    xml = session.get_input_xml()
    session.make_slist(
        xml,
        "gpu_mode",
        [
            session.SlistElem(key="cpu", name="CPU"),
            session.SlistElem(key="gpu", name="GPU"),
        ],
    )
    ET.dump(xml)