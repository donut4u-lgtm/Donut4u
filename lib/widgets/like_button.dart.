import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import '../models/post.dart';

// Remember results so scrolling does not ask Firebase again and again.
final Map<String, int> _likeCounts = {};
final Map<String, bool> _likedByMe = {};

class LikeButton extends StatefulWidget {
  final Post post;

  const LikeButton({super.key, required this.post});

  @override
  State<LikeButton> createState() => _LikeButtonState();
}

class _LikeButtonState extends State<LikeButton> {
  int _count = 0;
  bool _liked = false;
  bool _busy = false;

  bool get _ready => Firebase.apps.isNotEmpty;

  String? get _uid =>
      _ready ? FirebaseAuth.instance.currentUser?.uid : null;

  String get _mineKey => '${_uid ?? 'guest'}_${widget.post.id}';

  CollectionReference<Map<String, dynamic>> get _likes =>
      FirebaseFirestore.instance
          .collection('posts')
          .doc(widget.post.id)
          .collection('likes');

  @override
  void initState() {
    super.initState();
    _count = _likeCounts[widget.post.id] ?? widget.post.likes;
    _liked = _likedByMe[_mineKey] ?? false;
    _load();
  }

  Future<void> _load() async {
    if (!_ready) return;
    final uid = _uid;
    final haveCount = _likeCounts.containsKey(widget.post.id);
    final haveMine = uid == null || _likedByMe.containsKey(_mineKey);
    if (haveCount && haveMine) return;

    try {
      final agg = await _likes
          .count()
          .get()
          .timeout(const Duration(seconds: 10));
      final total = agg.count ?? 0;

      var mine = false;
      if (uid != null) {
        final doc = await _likes
            .doc(uid)
            .get()
            .timeout(const Duration(seconds: 10));
        mine = doc.exists;
        _likedByMe[_mineKey] = mine;
      }
      _likeCounts[widget.post.id] = total;

      if (mounted) {
        setState(() {
          _count = total;
          _liked = mine;
        });
      }
    } catch (_) {
      // No internet or no permission: keep showing what we have.
    }
  }

  Future<void> _toggle() async {
    final uid = _uid;
    if (uid == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please sign in first to like.')),
      );
      return;
    }
    if (_busy) return;
    _busy = true;

    final wasLiked = _liked;
    final oldCount = _count;
    setState(() {
      _liked = !wasLiked;
      _count = wasLiked ? (oldCount > 0 ? oldCount - 1 : 0) : oldCount + 1;
    });

    try {
      if (wasLiked) {
        await _likes
            .doc(uid)
            .delete()
            .timeout(const Duration(seconds: 15));
      } else {
        await _likes.doc(uid).set({
          'userId': uid,
          'createdAt': DateTime.now().toIso8601String(),
        }).timeout(const Duration(seconds: 15));
      }
      _likedByMe[_mineKey] = !wasLiked;
      _likeCounts[widget.post.id] = _count;
    } catch (_) {
      if (mounted) {
        setState(() {
          _liked = wasLiked;
          _count = oldCount;
        });
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Could not save your like. Try again.'),
          ),
        );
      }
    } finally {
      _busy = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(20),
      onTap: _toggle,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              _liked ? Icons.favorite : Icons.favorite_border,
              size: 18,
              color: _liked ? Colors.red : Colors.grey.shade700,
            ),
            const SizedBox(width: 4),
            Text(
              '$_count',
              style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
            ),
          ],
        ),
      ),
    );
  }
}
