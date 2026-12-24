from cloudinary_storage.storage import MediaCloudinaryStorage


class CKEditorCloudinaryStorage(MediaCloudinaryStorage):
    """
    Custom Cloudinary storage for CKEditor 5 uploads.
    """

    def _save(self, name, content):
        # Reset file pointer before uploading
        if hasattr(content, "seek"):
            content.seek(0)

        # Keep CKEditor images in a dedicated Cloudinary folder
        name = f"ckeditor5/{name}"

        return super()._save(name, content)