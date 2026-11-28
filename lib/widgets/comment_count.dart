import 'package:flutter/material.dart';
import '../models/post.dart';
import '../screens/comments_screen.dart';
import '../services/data_service.dart';

/// Speech-bubble button with the real number of comments.
/// Tap it to read and write comments.
class CommentCount extends StatefulWidget {
  final Post post;
  final bool bigButton;
  const CommentCount({super.key, required this.post, this.bigButton = false});

  @override
  State<CommentCount> createState() => _CommentCountState();
}

class _CommentCountState extends State<CommentCount> {
  final _data = DataService();

  @override
  void initState() {
    super.initState();
    _data.countsVersion.addListener(_changed);
    _data.loadCommentCount(widget.post.id);
  }

  @override
  void dispose() {
    _data.countsVersion.removeListener(_changed);
    super.dispose();
  }

  void _changed() {
    if (mounted) setState(() {});
  }

  void _open() {
    Navigator.push(
      context,
      MaterialPageRoute(builder: (_) => CommentsScreen(post: widget.post)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final n = _data.commentCountOf(widget.post.id) ?? widget.post.commentsCount;
    if (widget.bigButton) {
      return TextButton.icon(
        onPressed: _open,
        icon: const Icon(Icons.chat_bubble_outline, size: 20),
        label: Text(n == 0 ? 'Comments' : 'Comments ($n)'),
      );
    }
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: _open,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 4),
        child: Row(
          children: [
            Icon(Icons.chat_bubble_outline, size: 18, color: Colors.grey.shade700),
            const SizedBox(width: 4),
            Text('$n', style: TextStyle(fontSize: 13, color: Colors.grey.shade700)),
          ],
        ),
      ),
    );
  }
}
