"""
Example of a custom component, based on a service of SIC.

It changes the face detection service, so that it only returns the largest face. That is usually the person who is
closest to the camera.

Start Redis and then this service, from the main folder of this repository:

    python -m custom_components.custom_face_detection

Use it in an application in the same way as FaceDetection:

    from custom_components.custom_face_detection import CustomFaceDetection

    face_detection = CustomFaceDetection(input_source=desktop.camera)
"""

# Import the original component + SICComponentManager + SICConnector
from sic_framework.core.component_manager_python2 import SICComponentManager
from sic_framework.core.connector import SICConnector

# Import the modules necessary for custom functionality
from sic_framework.core.message_python2 import BoundingBoxesMessage
from sic_framework.services.face_detection.face_detection import FaceDetectionComponent


class CustomFaceDetectionComponent(FaceDetectionComponent):
    """
    Custom FaceDetectionComponent. Only returns the largest face.
    """

    def detect(self, image):
        # Let the original component find all faces
        faces = super().detect(image).bboxes

        # Custom logic can go here
        faces = sorted(faces, key=lambda face: face.w * face.h, reverse=True)

        return BoundingBoxesMessage(faces[:1])


class CustomFaceDetection(SICConnector):
    # every component needs a connector
    component_class = CustomFaceDetectionComponent
    # the connector and the component manager must use the same group
    component_group = "CustomFaceDetection"


def main():
    # Register the custom component in the component manager
    SICComponentManager(
        [CustomFaceDetectionComponent],
        component_group=CustomFaceDetection.component_group,
    )


if __name__ == "__main__":
    main()
