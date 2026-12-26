# Social Extreme — Stage 4

Stage 4 introduces the secure local media foundation.

## Added
- Multipart image/video/audio uploads
- Extension + MIME-type validation
- Per-media size limits
- Randomized stored filenames using UUIDs
- `secure_filename` sanitization for original names
- MediaAsset metadata model
- Image dimension extraction with Pillow
- Private-by-default media file route (owner-only at this stage)
- 24-hour Story model and upload flow
- Active Story display on the home feed
- `/api/stories`
- Analytics events for media uploads and Story creation
- Mobile-friendly Media Studio page

## Security notes
The current local file route requires authentication and only permits the asset owner to retrieve a file. For production, move binary storage to private object storage and serve short-lived signed URLs through a CDN/media service. Do not expose the upload directory directly through the web server.

Video/audio transcoding, virus scanning, image moderation, thumbnails, resumable uploads and CDN delivery are planned for later stages.
