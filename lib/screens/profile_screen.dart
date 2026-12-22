import 'dart:convert';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';
import '../models/post.dart';
import '../services/auth_service.dart';
import '../widgets/post_card.dart';

/// A person's public profile: photo, short bio and their posts.
/// The owner can also edit the bio and photo, delete posts, sign out
/// and delete the account.
class ProfileScreen extends StatefulWidget {
  final String userId;
  final String? name;

  const ProfileScreen({super.key, required this.userId, this.name});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  bool _loading = true;
  bool _busy = false;
  String? _error;
  String _bio = '';
  String _photo = '';
  String? _savedName;
  List<Post> _posts = [];

  FirebaseFirestore get _db => FirebaseFirestore.instance;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final userDoc = await _db
          .collection('users')
          .doc(widget.userId)
          .get()
          .timeout(const Duration(seconds: 15));
      final data = userDoc.data();
      if (data != null) {
        _bio = (data['bio'] ?? '').toString();
        _photo = (data['photo'] ?? '').toString();
        _savedName = data['displayName']?.toString();
      }

      // No orderBy here, so no extra Firebase index is needed.
      final snap = await _db
          .collection('posts')
          .where('authorId', isEqualTo: widget.userId)
          .limit(30)
          .get()
          .timeout(const Duration(seconds: 15));
      final list = snap.docs.map((d) => Post.fromMap(d.data())).toList();
      list.sort((a, b) => b.createdAt.compareTo(a.createdAt));
      _posts = list;
    } catch (e) {
      _error = 'Cannot load the profile. Check your internet and pull down to retry.';
    }
    if (mounted) setState(() => _loading = false);
  }

  void _say(String text) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  String _myName(AuthService auth) {
    final n = (auth.displayName ?? 'User').trim();
    return n.length > 40 ? n.substring(0, 40) : n;
  }

  Future<void> _saveProfile(AuthService auth, {String? bio, String? photo}) async {
    await _db.collection('users').doc(widget.userId).set({
      'displayName': _myName(auth),
      'bio': bio ?? _bio,
      'photo': photo ?? _photo,
      'updatedAt': DateTime.now().toIso8601String(),
    }).timeout(const Duration(seconds: 15));
  }

  Future<void> _editBio() async {
    final auth = context.read<AuthService>();
    final ctrl = TextEditingController(text: _bio);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('About me'),
        content: TextField(
          controller: ctrl,
          maxLength: 200,
          maxLines: 4,
          decoration: const InputDecoration(hintText: 'Write something short about you'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Save')),
        ],
      ),
    );
    if (ok != true) return;
    final text = ctrl.text.trim();
    setState(() => _busy = true);
    try {
      await _saveProfile(auth, bio: text);
      _bio = text;
      _say('Saved.');
    } catch (e) {
      _say('Could not save. Try again.');
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _editName() async {
    final auth = context.read<AuthService>();
    final ctrl = TextEditingController(text: auth.displayName ?? '');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('My name'),
        content: TextField(
          controller: ctrl,
          maxLength: 40,
          textCapitalization: TextCapitalization.words,
          decoration: const InputDecoration(hintText: 'Name that people will see'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Save')),
        ],
      ),
    );
    if (ok != true || !mounted) return;

    setState(() => _busy = true);
    final error = await auth.changeName(ctrl.text);
    if (error != null) {
      _say(error);
    } else {
      try {
        await _saveProfile(auth);
        _savedName = auth.displayName;
        await _renameMyPosts(_myName(auth));
        _say('Name saved.');
      } catch (e) {
        _say('Name changed, but old posts were not updated. Save it again later.');
      }
      if (mounted) await _load();
    }
    if (mounted) setState(() => _busy = false);
  }

  /// Puts the new name on the posts this person already made.
  Future<void> _renameMyPosts(String name) async {
    final snap = await _db
        .collection('posts')
        .where('authorId', isEqualTo: widget.userId)
        .limit(400)
        .get()
        .timeout(const Duration(seconds: 15));
    if (snap.docs.isEmpty) return;
    final batch = _db.batch();
    for (final d in snap.docs) {
      batch.update(d.reference, {'authorName': name});
    }
    await batch.commit().timeout(const Duration(seconds: 15));
  }

  Future<void> _changePhoto() async {
    final auth = context.read<AuthService>();
    try {
      final XFile? file = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 256,
        maxHeight: 256,
        imageQuality: 60,
      );
      if (file == null) return;
      final bytes = await file.readAsBytes();
      if (bytes.length > 100 * 1024) {
        _say('The photo is too big. Please choose a smaller one.');
        return;
      }
      final data = 'data:image/jpeg;base64,${base64Encode(bytes)}';
      setState(() => _busy = true);
      await _saveProfile(auth, photo: data);
      _photo = data;
      _say('Photo saved.');
    } catch (e) {
      _say('Could not save the photo. Try again.');
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _deletePost(Post p) async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete this post?'),
        content: const Text('This cannot be undone.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('No')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Delete')),
        ],
      ),
    );
    if (sure != true) return;
    try {
      await _db.collection('posts').doc(p.id).delete().timeout(const Duration(seconds: 15));
      if (mounted) setState(() => _posts.removeWhere((x) => x.id == p.id));
      _say('Post deleted.');
    } catch (e) {
      _say('Could not delete. Try again.');
    }
  }

  Future<void> _signOut() async {
    final auth = context.read<AuthService>();
    final sure = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Sign out?'),
        content: Text(auth.displayName ?? ''),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('No')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Sign out')),
        ],
      ),
    );
    if (sure != true) return;
    await auth.signOut();
    if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
  }

  Future<void> _deleteAccount() async {
    final auth = context.read<AuthService>();
    final user = FirebaseAuth.instance.currentUser;
    if (user == null || user.email == null) {
      _say('Please sign in again first.');
      return;
    }
    final pass = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete my account?'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Your account, profile and posts will be deleted for good. '
              'Type your password to confirm.',
            ),
            const SizedBox(height: 10),
            TextField(
              controller: pass,
              obscureText: true,
              decoration: const InputDecoration(labelText: 'Password'),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (ok != true) return;

    setState(() => _busy = true);
    try {
      await user.reauthenticateWithCredential(
        EmailAuthProvider.credential(email: user.email!, password: pass.text),
      );

      // Delete the person's posts (up to 400 at a time, a few rounds).
      for (var round = 0; round < 5; round++) {
        final snap = await _db
            .collection('posts')
            .where('authorId', isEqualTo: widget.userId)
            .limit(400)
            .get();
        if (snap.docs.isEmpty) break;
        final batch = _db.batch();
        for (final d in snap.docs) {
          batch.delete(d.reference);
        }
        await batch.commit();
      }
      await _db.collection('users').doc(widget.userId).delete();
      await user.delete();
      await auth.signOut();
      _say('Your account was deleted.');
      if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
      return;
    } on FirebaseAuthException catch (e) {
      if (e.code == 'wrong-password' || e.code == 'invalid-credential') {
        _say('Wrong password.');
      } else {
        _say('Could not delete the account (${e.code}).');
      }
    } catch (e) {
      _say('Could not delete the account. Try again.');
    }
    if (mounted) setState(() => _busy = false);
  }

  Widget _avatar(String name) {
    ImageProvider? image;
    if (_photo.startsWith('data:image')) {
      try {
        image = MemoryImage(base64Decode(_photo.substring(_photo.indexOf(',') + 1)));
      } catch (_) {
        image = null;
      }
    }
    return CircleAvatar(
      radius: 44,
      backgroundColor: const Color(0xFFFF6B6B),
      backgroundImage: image,
      child: image == null
          ? Text(
              name.isNotEmpty ? name[0].toUpperCase() : '?',
              style: const TextStyle(color: Colors.white, fontSize: 34, fontWeight: FontWeight.bold),
            )
          : null,
    );
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthService>();
    final isMe = auth.isLoggedIn && auth.userId == widget.userId;
    final name = isMe
        ? (auth.displayName ?? 'User')
        : (_savedName ?? widget.name ?? 'User');

    return Scaffold(
      appBar: AppBar(title: Text(isMe ? 'My profile' : name)),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.only(bottom: 30),
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 20, 16, 8),
              child: Column(
                children: [
                  GestureDetector(
                    onTap: isMe && !_busy ? _changePhoto : null,
                    child: Stack(
                      alignment: Alignment.bottomRight,
                      children: [
                        _avatar(name),
                        if (isMe)
                          const CircleAvatar(
                            radius: 14,
                            backgroundColor: Colors.white,
                            child: Icon(Icons.camera_alt, size: 16),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                  Text(
                    name,
                    style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800),
                  ),
                  if (isMe)
                    TextButton.icon(
                      onPressed: _busy ? null : _editName,
                      icon: const Icon(Icons.badge_outlined, size: 16),
                      label: const Text('Edit name'),
                    ),
                  const SizedBox(height: 8),
                  Text(
                    _bio.isEmpty ? (isMe ? 'Add a short bio.' : 'No bio yet.') : _bio,
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.grey.shade800, height: 1.35),
                  ),
                  if (isMe) ...[
                    const SizedBox(height: 8),
                    OutlinedButton.icon(
                      onPressed: _busy ? null : _editBio,
                      icon: const Icon(Icons.edit, size: 16),
                      label: const Text('Edit bio'),
                    ),
                  ],
                ],
              ),
            ),
            if (_busy) const LinearProgressIndicator(),
            const Divider(height: 24),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(
                _loading ? 'Posts' : 'Posts (${_posts.length})',
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
              ),
            ),
            if (_loading)
              const Padding(
                padding: EdgeInsets.all(30),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (_error != null)
              Padding(
                padding: const EdgeInsets.all(20),
                child: Text(_error!, textAlign: TextAlign.center),
              )
            else if (_posts.isEmpty)
              Padding(
                padding: const EdgeInsets.all(30),
                child: Center(
                  child: Text(
                    isMe ? 'You have not posted yet.' : 'No posts yet.',
                    style: TextStyle(color: Colors.grey.shade600),
                  ),
                ),
              )
            else
              for (final p in _posts) ...[
                PostCard(post: p),
                if (isMe)
                  Align(
                    alignment: Alignment.centerRight,
                    child: Padding(
                      padding: const EdgeInsets.only(right: 14),
                      child: TextButton.icon(
                        onPressed: _busy ? null : () => _deletePost(p),
                        icon: const Icon(Icons.delete_outline, size: 18, color: Colors.red),
                        label: const Text('Delete post', style: TextStyle(color: Colors.red)),
                      ),
                    ),
                  ),
              ],
            if (isMe) ...[
              const Divider(height: 32),
              ListTile(
                leading: const Icon(Icons.logout),
                title: const Text('Sign out'),
                onTap: _busy ? null : _signOut,
              ),
              ListTile(
                leading: const Icon(Icons.delete_forever, color: Colors.red),
                title: const Text('Delete my account', style: TextStyle(color: Colors.red)),
                onTap: _busy ? null : _deleteAccount,
              ),
            ],
          ],
        ),
      ),
    );
  }
}
