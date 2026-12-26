// QGIS expressions are a small programming language: loops over lists, whole layers read in at once, geometry. A model
// wrote a line of sight solver in the field calculator with it. This library, called once when the app has started,
// puts a function that only says "switched off" in the place of every one that is not on the list below. Fields, sums,
// comparisons, text and CASE are not functions and always work.
#include <qgsexpression.h>
#include <qgsexpressionfunction.h>

static const QSet<QString> ALLOWED = {
  "abs", "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "radians", "degrees", "exp", "ln", "log10", "log",
  "round", "floor", "ceil", "pi", "min", "max", "clamp", "if", "coalesce", "nullif", "to_int", "to_real", "to_string",
  "concat", "upper", "lower", "title", "trim", "length", "left", "right", "format_number", "$id", "$area", "$length",
  "$perimeter", "$x", "$y",
};

class Off : public QgsExpressionFunction
{
  public:
    Off( const QgsExpressionFunction *old )
      : QgsExpressionFunction( old->name(), -1, old->groups() ) {}

    QVariant func( const QVariantList &, const QgsExpressionContext *, QgsExpression *parent, const QgsExpressionNodeFunction * ) override
    {
      parent->setEvalErrorString( QStringLiteral( "the function %1 is switched off here" ).arg( name() ) );
      return QVariant();
    }

    QVariant run( QgsExpressionNode::NodeList *, const QgsExpressionContext *context, QgsExpression *parent, const QgsExpressionNodeFunction *node ) override
    {
      return func( {}, context, parent, node );
    }
};

// Returns how many functions were switched off.
extern "C" int switch_off()
{
  QList<QgsExpressionFunction *> &all = const_cast<QList<QgsExpressionFunction *> &>( QgsExpression::Functions() );
  int off = 0;
  for ( QgsExpressionFunction *&f : all )
  {
    if ( !ALLOWED.contains( f->name() ) )
    {
      f = new Off( f );
      off++;
    }
  }
  return off;
}
