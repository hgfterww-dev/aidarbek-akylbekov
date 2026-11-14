import 'dart:io';

import '../domain/i18n.dart';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../data/repository.dart';
import '../domain/models.dart';
import 'job_screen.dart';
import 'providers.dart';
import 'widgets.dart';

const maxNotePhotos = 5;

class NoteScreen extends ConsumerStatefulWidget {
  const NoteScreen(this.job, {super.key});

  final Job job;

  @override
  ConsumerState<NoteScreen> createState() => _NoteScreenState();
}

class _NoteScreenState extends ConsumerState<NoteScreen> {
  final _body = TextEditingController();
  final _photos = <XFile>[];
  String _visibility = 'INTERNAL';
  bool _busy = false;

  Future<void> _pick(ImageSource source) async {
    final picker = ImagePicker();
    final left = maxNotePhotos - _photos.length;
    final files = source == ImageSource.camera
        ? [?await picker.pickImage(source: source, imageQuality: 85, maxWidth: 2560)]
        : await picker.pickMultiImage(imageQuality: 85, maxWidth: 2560, limit: left > 1 ? left : null);
    for (final f in files.take(left)) {
      if (await File(f.path).length() > 10 * 1024 * 1024) {
        if (mounted) showInfo(context, tr('{name} is larger than 10 MiB and was skipped', {'name': f.name}));
        continue;
      }
      setState(() => _photos.add(f));
    }
  }

  Future<void> _save() async {
    final me = ref.read(authProvider).me!;
    setState(() => _busy = true);
    try {
      await ref
          .read(queueRepoProvider)
          .enqueueNote(
            orgId: me.currentOrgId!,
            userId: me.userId,
            requestId: widget.job.id,
            requestTitle: '#${widget.job.number} ${widget.job.title}',
            assignmentId: widget.job.assignment!.id,
            body: _body.text.trim(),
            visibility: _visibility,
            photos: [for (final p in _photos) PickedPhoto(p.path, p.name)],
          );
      final online = ref.read(onlineProvider);
      if (online) ref.read(syncProvider.notifier).syncNow();
      if (mounted) {
        showInfo(context, online ? tr('Note saved, sending...') : tr('Saved offline. Pending sync.'));
        Navigator.pop(context);
      }
    } catch (e) {
      if (mounted) showApiError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final online = ref.watch(onlineProvider);
    final ok = _body.text.trim().isNotEmpty && !_busy;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Note for #{n}', {'n': widget.job.number}))),
      body: Column(
        children: [
          const OfflineBanner(),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Text(
                  online
                      ? tr('The note is saved on this device first and sent right away.')
                      : tr(
                          'You are offline. The note and photos are saved on this device and sent automatically when the server is reachable.',
                        ),
                ),
                SizedBox(height: 12),
                TextField(
                  controller: _body,
                  maxLines: 6,
                  maxLength: 5000,
                  onChanged: (_) => setState(() {}),
                  decoration: InputDecoration(labelText: tr('Work note'), border: OutlineInputBorder()),
                ),
                SegmentedButton<String>(
                  segments: [
                    ButtonSegment(value: 'INTERNAL', label: Text(tr('Internal')), icon: Icon(Icons.lock_outline)),
                    ButtonSegment(value: 'PUBLIC', label: Text(tr('Customer-visible')), icon: Icon(Icons.public)),
                  ],
                  selected: {_visibility},
                  onSelectionChanged: (s) => setState(() => _visibility = s.first),
                ),
                const SizedBox(height: 16),
                Text(
                  tr('Photos ({n}/{max})', {'n': _photos.length, 'max': maxNotePhotos}),
                  style: Theme.of(context).textTheme.titleSmall,
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final (i, p) in _photos.indexed)
                      PhotoThumb(p.path, onRemove: () => setState(() => _photos.removeAt(i))),
                  ],
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    OutlinedButton.icon(
                      onPressed: _photos.length < maxNotePhotos ? () => _pick(ImageSource.camera) : null,
                      icon: const Icon(Icons.photo_camera),
                      label: Text(tr('Camera')),
                    ),
                    const SizedBox(width: 8),
                    OutlinedButton.icon(
                      onPressed: _photos.length < maxNotePhotos ? () => _pick(ImageSource.gallery) : null,
                      icon: const Icon(Icons.photo_library),
                      label: Text(tr('Gallery')),
                    ),
                  ],
                ),
                const SizedBox(height: 24),
                FilledButton(
                  onPressed: ok ? _save : null,
                  child: Text(online ? tr('Save and send') : tr('Save to queue')),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
