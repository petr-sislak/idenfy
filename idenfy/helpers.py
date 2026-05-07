import os

from django.conf import settings


def get_idenfy_document_path(instance, filename, doc_type="document"):
    ext = os.path.splitext(filename)[1]  # .jpg, .png
    return os.path.join(
        settings.DOCUMENT_DIR,
        "idenfy",
        "{}{}{}".format(instance.client_id, doc_type, ext),
    )


def get_idenfy_front_path(instance, filename):
    return get_idenfy_document_path(instance, filename, "_front")


def get_idenfy_back_path(instance, filename):
    return get_idenfy_document_path(instance, filename, "_back")


def get_idenfy_selfie_path(instance, filename):
    return get_idenfy_document_path(instance, filename, "_selfie")
